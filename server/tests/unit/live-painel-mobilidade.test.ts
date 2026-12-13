// NAUTAM-DT-02 — seção experimental de mobilidade no painel e no endpoint público.
import Fastify from 'fastify'
import helmet from '@fastify/helmet'
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'

const estado: { runs: any[] } = { runs: [] }
vi.mock('../../src/db', () => ({
  prisma: {
    liveRun: {
      findFirst: vi.fn(async ({ where }: any = {}) => {
        let r = [...estado.runs].sort((a, b) => b.slotUtc - a.slotUtc)
        if (where?.status?.in) r = r.filter((x) => where.status.in.includes(x.status))
        if (where?.measuredSnrDb) r = r.filter((x) => x.measuredSnrDb != null)
        if (where?.mobilityFrame) r = r.filter((x) => x.mobilityFrame != null)
        return r[0] ?? null
      }),
      findMany: vi.fn(async () => []),
    },
    liveObservation: { findFirst: vi.fn(async () => null) },
    $queryRaw: vi.fn(async () => []),
  },
}))

const { liveRoutes, limparCache, DECLARACAO, mobilidadePublica } = await import('../../src/routes/live')
const { processarRegistros } = await import('../../src/live/smtr')
const { executarQuadroMobilidade, quadroIndisponivel } = await import('../../src/live/mobilidade')
const app = Fastify()

const DIR = join(__dirname, '..', 'fixtures', 'smtr')
const FIX = JSON.parse(readFileSync(join(DIR, readdirSync(DIR).filter((n) => n.endsWith('.json')).sort()[0]), 'utf8'))

function quadroReal(semVeiculo?: string) {
  const coletadoEm = new Date(FIX._proveniencia.coletadoEm)
  const p = processarRegistros(FIX.data.filter((r: any) => r.id_veiculo !== semVeiculo), '483', coletadoEm)
  const res = { fonte: 'smtr' as const, ok: true, erro: null, servico: '483', minutoConsultado: FIX.minuto_utc, coletadoEm: coletadoEm.toISOString(),
    paginas: 1, duracaoMs: 150, provedores: {}, registros: FIX.data.length, veiculosNaLinha: p.leituras.length, rejeitadas: p.rejeitadas, divergencias: p.divergencias, leituras: p.leituras }
  return { slot: coletadoEm, q: executarQuadroMobilidade(res, coletadoEm.toISOString()) }
}

beforeAll(async () => {
  await app.register(helmet)
  await app.register(liveRoutes)
  await app.ready()
})
beforeEach(() => { limparCache(); estado.runs = [] })

describe('seção experimental de mobilidade', () => {
  it('página traz a seção, a classificação de espelho digital e a declaração existente', async () => {
    const html = (await app.inject('/live')).body
    expect(html).toContain('Mobilidade urbana — experimental')
    expect(html).toContain('Espelho digital operacional')
    expect(html).toContain('não homologado')
    expect(html).toContain(DECLARACAO)
    expect(html).not.toMatch(/tempo real/i)
    const js = (await app.inject('/live/app.js')).body
    expect(js).toContain('renderMobilidade')
    expect(js).not.toMatch(/tempo real|latitude|longitude/i)
  })

  it('endpoint: linha, mapa versionado, canais com observado e reconstruído, idade, licença; sem coordenadas', async () => {
    const { slot, q } = quadroReal('B31001')
    estado.runs = [{ id: 1, slotUtc: slot, status: 'succeeded', completedAt: slot, mobilityFrame: q }]
    const r = await app.inject('/api/live/public')
    const m = r.json().mobilidade
    expect(m.mapa).toMatchObject({ versao: 'mob-483-v0', status: 'experimental, não homologado', servico: '483' })
    expect(m.unidade.status).toContain('inferida')
    expect(m.fonte.attribution).toBe('Secretaria Municipal de Transportes — SMTR, Prefeitura da Cidade do Rio de Janeiro — PCRJ')
    expect(m.fonte.licenseName).toBe('CC BY 4.0')
    expect(m.canais).toHaveLength(12)
    const ausente = m.canais.find((c: any) => c.idVeiculo === 'B31001')
    expect(ausente).toMatchObject({ estado: 'ausente', velocidadeObservada: null, velocidadeReconstruida: null, idadeApresentacaoS: null })
    const obs = m.canais.find((c: any) => c.estado === 'observado')
    expect(obs).toMatchObject({ velocidadeObservada: expect.any(Number), velocidadeReconstruida: expect.any(Number), erroProtocolo: expect.any(Number), observedAt: expect.any(String) })
    expect(obs.idadeApresentacaoS).toBeGreaterThan(obs.idadeIngestaoS - 1)
    expect(m.quadro.hashPcmSha256).toMatch(/^[0-9a-f]{64}$/)
    expect(r.body).not.toMatch(/latitude|longitude|coordinates/i)
  })

  it('quadro antigo marcado como desatualizado; fonte indisponível sem quadro; sem execução: null', () => {
    const { q } = quadroReal()
    const agora = new Date()
    expect(mobilidadePublica({ slotUtc: new Date(agora.getTime() - 20 * 60_000), mobilityFrame: q }, agora)!.desatualizado).toBe(true)
    expect(mobilidadePublica({ slotUtc: new Date(agora.getTime() - 2 * 60_000), mobilityFrame: q }, agora)!.desatualizado).toBe(false)
    const ind = quadroIndisponivel({ ...(q as any).fonte, fonte: 'smtr', ok: false, erro: 'SMTR: HTTP 502', leituras: [] })
    const p = mobilidadePublica({ slotUtc: agora, mobilityFrame: ind }, agora)!
    expect(p).toMatchObject({ quadro: null, canais: [], metricas: null, fonte: { ok: false, erro: 'SMTR: HTTP 502' } })
    expect(mobilidadePublica(null)).toBeNull()
    expect(mobilidadePublica({ slotUtc: agora, mobilityFrame: null })).toBeNull()
  })

  it('a falta de quadro de mobilidade não muda o estado de saúde do painel', async () => {
    const t = new Date(Date.now() - 2 * 60_000)
    estado.runs = [{ id: 1, slotUtc: t, status: 'succeeded', completedAt: t }]
    const d = (await app.inject('/api/live/public')).json()
    expect(d.estado).toBe('normal')
    expect(d.mobilidade).toBeNull()
  })
})
