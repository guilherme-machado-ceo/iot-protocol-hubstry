// NAUTAM-DT-02 — retenção e persistência da mobilidade num PostgreSQL ISOLADO.
// Só roda com NAUTAM_DB_TEST=1 (CI com PostgreSQL de serviço, ou banco local
// descartável). Nunca apontar para produção: o teste apaga as tabelas Live*.
import { PrismaClient } from '@prisma/client'
import { afterAll, beforeEach, describe, expect, it } from 'vitest'
import { aplicarRetencaoMobilidade } from '../../src/live/mobilidade'
import { executar } from '../../src/live/ingestao'
import type { Fetch } from '../../src/live/tipos'
import { AGORA, fetchCom } from '../unit/fontes-falsas'

const ATIVO = process.env.NAUTAM_DB_TEST === '1'
const url = process.env.DATABASE_URL ?? ''
// Trava de segurança: só bancos locais.
const LOCAL = /@(localhost|127\.0\.0\.1|pg)(:\d+)?\//.test(url)

describe.skipIf(!ATIVO)('ingestão e retenção (PostgreSQL isolado)', () => {
  const prisma = new PrismaClient()
  const agora = new Date('2026-12-13T15:00:00Z')
  const dia = 86_400_000
  const base = { stationRef: 'x', parameter: 'p', value: 1, unit: 'u', licenseName: 'l', licenseUrl: 'u', attribution: 'a', sourceUrl: 's' }

  beforeEach(async () => {
    if (!LOCAL) throw new Error('NAUTAM_DB_TEST exige DATABASE_URL local')
    await prisma.liveObservation.deleteMany({})
    await prisma.liveRun.deleteMany({})
  })
  afterAll(async () => { await prisma.$disconnect() })

  it('apaga só SMTR com mais de 30 dias e anula só mobilityFrame antigos', async () => {
    await prisma.liveObservation.createMany({ data: [
      { ...base, provider: 'smtr', sensorRef: 'smtr:A:velocidade', observedAt: new Date(agora.getTime() - 31 * dia) },
      { ...base, provider: 'smtr', sensorRef: 'smtr:A:velocidade', observedAt: new Date(agora.getTime() - 29 * dia) },
      { ...base, provider: 'openaq', sensorRef: 'openaq:sensor:1', observedAt: new Date(agora.getTime() - 400 * dia) },
      { ...base, provider: 'ons', sensorRef: 'ons:SIN:val_carga', observedAt: new Date(agora.getTime() - 400 * dia) },
    ] })
    await prisma.liveRun.createMany({ data: [
      { slotUtc: new Date(agora.getTime() - 31 * dia), status: 'succeeded', sources: ['openaq', 'ons', 'smtr'], metrics: { m: 1 }, mobilityFrame: { q: 1 } },
      { slotUtc: new Date(agora.getTime() - 29 * dia), status: 'succeeded', sources: ['openaq', 'ons', 'smtr'], metrics: { m: 2 }, mobilityFrame: { q: 2 } },
      { slotUtc: new Date(agora.getTime() - 40 * dia), status: 'succeeded', sources: ['openaq', 'ons'], metrics: { m: 3 } },
    ] })
    const r = await aplicarRetencaoMobilidade(prisma, agora)
    expect(r).toMatchObject({ observacoesApagadas: 1, quadrosAnulados: 1 })
    const obs = await prisma.liveObservation.findMany({ orderBy: { observedAt: 'asc' } })
    expect(obs.map((o) => o.provider).sort()).toEqual(['ons', 'openaq', 'smtr'])
    const runs = await prisma.liveRun.findMany({ orderBy: { slotUtc: 'asc' } })
    expect(runs.map((x) => [x.metrics, x.mobilityFrame])).toEqual([[{ m: 3 }, null], [{ m: 1 }, null], [{ m: 2 }, { q: 2 }]])
    // Idempotente.
    expect(await aplicarRetencaoMobilidade(prisma, agora)).toMatchObject({ observacoesApagadas: 0, quadrosAnulados: 0 })
  })

  // R05: no slot cheio, o job aplica a retenção com a mobilidade desligada e com a SMTR fora do ar.
  it('job no slot cheio aplica a retenção sem depender da flag nem da coleta SMTR; dados principais preservados', async () => {
    const f = (async () => new Response('indisponível', { status: 503 })) as unknown as Fetch
    for (const [i, mob] of [false, true].entries()) {
      await prisma.liveObservation.deleteMany({})
      await prisma.liveRun.deleteMany({})
      const slot = new Date(Date.UTC(2026, 11, 13, 15 + i, 0))
      const velho = new Date(slot.getTime() - 31 * dia)
      await prisma.liveObservation.createMany({ data: [
        { ...base, provider: 'smtr', sensorRef: 'smtr:A:velocidade', observedAt: velho },
        { ...base, provider: 'ons', sensorRef: 'ons:SIN:val_carga', observedAt: velho },
      ] })
      await prisma.liveRun.create({ data: { slotUtc: velho, status: 'succeeded', sources: ['openaq', 'ons', 'smtr'], metrics: { m: 1 }, noiseSeed: '7', mobilityFrame: { q: 1 } } })
      const r = await executar(prisma, { slot, agora: new Date(slot.getTime() + 20_000), f, mobilidade: mob })
      expect(r.retencaoMobilidade).toMatchObject({ observacoesApagadas: 1, quadrosAnulados: 1 })
      expect((await prisma.liveObservation.findMany()).map((o) => o.provider)).toEqual(['ons'])
      const antigo = await prisma.liveRun.findFirstOrThrow({ where: { slotUtc: velho } })
      expect([antigo.status, antigo.metrics, antigo.noiseSeed, antigo.mobilityFrame]).toEqual(['succeeded', { m: 1 }, '7', null])
    }
  })

  it('job real com fonte SMTR fora do ar: run e quadros existentes seguem; mobilityFrame registra o motivo', async () => {
    const f = (async () => new Response('indisponível', { status: 503 })) as unknown as Fetch
    const r = await executar(prisma, { agora, f, mobilidade: true })
    expect(r.status).toBe('failed') // OpenAQ e ONS também falham neste fetch: o status vem só delas
    const run = await prisma.liveRun.findFirstOrThrow({ where: { id: r.runId } })
    expect(run.errorCode).toBe('sem_dados')
    expect(run.errorDetail ?? '').not.toContain('smtr')
    expect(run.mobilityFrame).toMatchObject({ quadro: null, fonte: { ok: false, erro: 'SMTR: HTTP 503' } })
  })

  // Slot recuperável: as condições do UPDATE e a chave estrangeira valem no banco real.
  it('slot que falhou é refeito; tentativas simultâneas não o levam juntas; referência órfã é recusada', async () => {
    const f = (async () => new Response('indisponível', { status: 503 })) as unknown as Fetch
    const a = await executar(prisma, { agora, f })
    expect(a.status).toBe('failed')
    const r = await Promise.all([1, 2, 3].map(() => executar(prisma, { agora, f })))
    expect(r.filter((x) => x.status === 'failed').length).toBeGreaterThanOrEqual(1)
    expect(await prisma.liveRun.count()).toBe(1)

    await prisma.liveRun.updateMany({ data: { status: 'running', startedAt: new Date() } })
    expect((await executar(prisma, { agora, f })).status).toBe('slot_ocupado')
    await prisma.liveRun.updateMany({ data: { startedAt: new Date(Date.now() - 11 * 60_000) } })
    expect((await executar(prisma, { agora, f })).status).toBe('failed')

    await expect(prisma.liveObservation.create({ data: { ...base, provider: 'ons', sensorRef: 's', observedAt: agora, firstRunId: 99999999 } })).rejects.toThrow()
  })

  // C2: a tentativa lenta fica parada na coleta; a outra retoma o slot e termina.
  it('tentativa que perdeu o slot não grava nada, nem mobilidade; os dados são só da que o retomou', async () => {
    const ok = fetchCom('ok')
    let liberar = () => {}
    const espera = new Promise<void>((r) => { liberar = r })
    const lento = (async (...a: Parameters<typeof ok>) => { const r = await ok(...a); await espera; return r }) as typeof ok
    const antiga = executar(prisma, { agora: AGORA, f: lento, mobilidade: true }).then(() => 'gravou', (e: Error) => e.message)
    while (await prisma.liveRun.count() === 0) await new Promise((r) => setTimeout(r, 20))
    await prisma.liveRun.updateMany({ data: { startedAt: new Date(Date.now() - 11 * 60_000) } })

    // A nova roda sem mobilidade: qualquer leitura SMTR no banco só poderia vir da antiga.
    const nova = await executar(prisma, { agora: AGORA, f: ok, mobilidade: false })
    expect(nova.status).toBe('succeeded')
    const antes = await prisma.liveRun.findFirstOrThrow()
    liberar()
    expect(await antiga).toContain('retomado')
    expect(await prisma.liveObservation.count({ where: { provider: 'smtr' } })).toBe(0)
    expect(await prisma.liveObservation.count()).toBe(nova.novas)
    expect(await prisma.liveRun.findFirstOrThrow()).toEqual(antes)
  })

  it('reserva travada: a retomada espera a transação que está gravando e depois não acha slot livre', async () => {
    const slotUtc = new Date('2026-12-13T16:00:00Z')
    const velho = new Date(Date.now() - 11 * 60_000)
    const { id } = await prisma.liveRun.create({ data: { slotUtc, status: 'running', sources: [], startedAt: velho } })
    let retomada: Promise<{ status: string }> | undefined
    await prisma.$transaction(async (tx) => {
      await tx.liveRun.updateMany({ where: { id, status: 'running', startedAt: velho }, data: { status: 'running' } })
      retomada = executar(prisma, { slot: slotUtc, agora: slotUtc, f: fetchCom('falha') })
      await new Promise((r) => setTimeout(r, 300))
      await tx.liveRun.updateMany({ where: { id }, data: { status: 'succeeded' } })
    })
    expect((await retomada!).status).toBe('slot_ocupado')
    expect((await prisma.liveRun.findFirstOrThrow()).status).toBe('succeeded')
  })
})
