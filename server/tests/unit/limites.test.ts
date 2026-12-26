import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'

// App completo (build de src/index.ts), com autenticação real e banco simulado.
const chaves = new Map<string, Record<string, unknown>>()
const upsert = vi.fn(async ({ create }: { create: Record<string, unknown> }) => create)
vi.mock('../../src/db', () => ({
  disconnectPrisma: vi.fn(),
  prisma: {
    $queryRaw: vi.fn(async () => [1]),
    apiKey: { findUnique: vi.fn(async ({ where }: { where: { prefix: string } }) => chaves.get(where.prefix) ?? null), update: vi.fn(async () => ({})) },
    device: { upsert },
  },
}))
process.env.GIT_COMMIT = 'abc123'
process.env.LOG_LEVEL = 'silent'

const { generateKey } = await import('../../src/keys')
const { build } = await import('../../src/index')
const { LIMITE_POR_MINUTO, LIMITE_CALCULO } = await import('../../src/limites')
let app: Awaited<ReturnType<typeof build>>
const { key, prefix, keyHash } = generateKey()
chaves.set(prefix, { id: 1, prefix, keyHash, scopes: ['devices:write', 'harmonic:compute'], revokedAt: null, expiresAt: null })

beforeAll(async () => { app = await build(); await app.ready() })
afterAll(async () => { await app.close() })

const registrar = (payload: unknown, ip = '203.0.113.9') => app.inject({ method: 'POST', url: '/api/devices/register',
  headers: { 'x-api-key': key, 'x-forwarded-for': ip }, payload: payload as object })

describe('erros de validação', () => {
  it.each([
    ['identificador vazio', { deviceId: '' }],
    ['sensores demais', { deviceId: 'd', sensors: Array(65).fill('s') }],
    ['frequência negativa', { deviceId: 'd', fundamentalFreq: -1 }],
    ['tipo longo demais', { deviceId: 'd', deviceType: 'x'.repeat(65) }],
    ['canais demais', { deviceId: 'd', harmonicChannels: Object.fromEntries(Array.from({ length: 65 }, (_, i) => [`c${i}`, 'x'])) }],
  ])('%s: 400, não 500', async (_n, corpo) => {
    const r = await registrar(corpo)
    expect(r.statusCode).toBe(400)
    expect(r.json()).toMatchObject({ error: 'bad_request' })
    expect(upsert).not.toHaveBeenCalled()
  })

  it('falha interna: 500 sem detalhes', async () => {
    upsert.mockRejectedValueOnce(new Error('senha do banco em postgres://x'))
    const r = await registrar({ deviceId: 'd' })
    expect(r.statusCode).toBe(500)
    expect(r.json()).toEqual({ error: 'internal_error', message: 'Erro interno.' })
  })

  it('corpo malformado continua 400', async () => {
    const r = await app.inject({ method: 'POST', url: '/api/devices/register', headers: { 'x-api-key': key, 'content-type': 'application/json' }, payload: '{' })
    expect(r.statusCode).toBe(400)
  })
})

describe('limite de requisições', () => {
  const pedir = (url: string, ip: string, extra = {}) => app.inject({ url, headers: { 'x-forwarded-for': ip, ...extra } })

  it('rota de cálculo: 429 a partir do teto, sem afetar outro endereço', async () => {
    const h = { 'x-api-key': key }
    const max = LIMITE_CALCULO.rateLimit.max
    for (let i = 0; i < max; i++) expect((await pedir('/api/harmonic/channels', '198.51.100.1', h)).statusCode).toBe(200)
    expect((await pedir('/api/harmonic/channels', '198.51.100.1', h)).statusCode).toBe(429)
    expect((await pedir('/api/harmonic/channels', '198.51.100.2', h)).statusCode).toBe(200)
  })

  it('endereço forjado no cabeçalho não escapa do limite; sondas ficam de fora', async () => {
    // O balanceador acrescenta o endereço real no fim da lista.
    for (let i = 0; i < LIMITE_POR_MINUTO; i++) await pedir('/api/health', `1.2.3.${i % 250}, 203.0.113.7`)
    expect((await pedir('/api/health', '9.9.9.9, 203.0.113.7')).statusCode).toBe(429)
    expect((await pedir('/api/readyz', '203.0.113.7')).statusCode).toBe(200)
    expect((await pedir('/api/livez', '203.0.113.7')).statusCode).toBe(200)
  })
})

describe('processamento e identificação', () => {
  it('/api/health informa o commit da imagem', async () => {
    expect((await app.inject('/api/health')).json()).toMatchObject({ status: 'ok', commit: 'abc123' })
  })

  it('/fft recusa limiar abaixo de -120 dB', async () => {
    const r = await app.inject({ method: 'POST', url: '/api/harmonic/fft', headers: { 'x-api-key': key }, payload: { thresholdDb: -300 } })
    expect(r.statusCode).toBe(400)
  })

  it('DFT direta no maior tamanho aceito fica abaixo de 200 ms e acha o tom', async () => {
    const { rfftMagnitudes } = await import('../../src/protocol/h16')
    const n = 4094
    const x = Float64Array.from({ length: n }, (_, i) => Math.sin((2 * Math.PI * 300 * i) / n))
    const t0 = performance.now()
    const m = rfftMagnitudes(x)
    expect(performance.now() - t0).toBeLessThan(200)
    expect(m[300]).toBeCloseTo(n / 2, 6)
    expect(Math.max(...m.filter((_, k) => k !== 300))).toBeLessThan(1e-6)
  })
})
