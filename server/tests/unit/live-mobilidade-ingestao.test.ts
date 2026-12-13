// NAUTAM-DT-02 — isolamento da mobilidade no job de ingestão.
// OpenAQ/ONS com as mesmas respostas simuladas de live.test.ts; SMTR com fixture
// real (precisão geográfica reduzida) ou com falha.
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { executar, mobilidadeAtiva, type BancoLive } from '../../src/live/ingestao'
import type { Fetch } from '../../src/live/tipos'
import { SMTR_TIMEOUT_MS } from '../../src/live/config'

const DIR = join(__dirname, '..', 'fixtures', 'smtr')
const SMTR = JSON.parse(readFileSync(join(DIR, readdirSync(DIR).filter((n) => n.endsWith('.json')).sort()[0]), 'utf8'))
// O job roda 2 min e alguns segundos depois do minuto consultado, como em produção.
const AGORA = new Date(new Date(SMTR.minuto_utc).getTime() + 2 * 60_000 + 20_000)

const CAUDA = `SIN;SISTEMA INTERLIGADO NACIONAL;${new Date(AGORA.getTime() - 30 * 3_600_000 - 3 * 3_600_000).toISOString().slice(0, 13).replace('T', ' ')}:00:00;51080.512;11371.368;11567.566;0.0;74019.45;0.0\n`

const pendente = (init?: RequestInit) =>
  new Promise<Response>((_, rej) => init!.signal!.addEventListener('abort', () => rej(new DOMException('timeout', 'TimeoutError'))))
const RESPOSTA_SMTR = {
  ok: () => Response.json(SMTR),
  falha: () => new Response('erro', { status: 502 }),
  lenta: (init?: RequestInit) => pendente(init),
}
function fetchCom(smtr: keyof typeof RESPOSTA_SMTR): Fetch {
  return (async (url: string | URL, init?: RequestInit) => {
    const u = String(url)
    if (u.startsWith('https://its.mobilidade.rio/')) return RESPOSTA_SMTR[smtr](init)
    return u.includes('BALANCO_ENERGIA_SUBSISTEMA_') ? new Response(CAUDA, { status: 206 }) : new Response('nf', { status: 404 })
  }) as unknown as Fetch
}

// Mesma chave única do banco: (provider, sensorRef, observedAt).
const chaveUnica = (o: Record<string, any>) => `${o.provider}|${o.sensorRef}|${+o.observedAt}`
const mesmaChave = (a: Record<string, any>, b: Record<string, any>) => chaveUnica(a) === chaveUnica(b)

function banco() {
  const runs: Record<string, any>[] = []
  const obs: Record<string, any>[] = []
  const db: BancoLive = {
    liveRun: {
      async create({ data }) { const r = { id: runs.length + 1, ...data }; runs.push(r); return r },
      async update({ where, data }) { Object.assign(runs.find((r) => r.id === where.id)!, data); return {} },
    },
    liveObservation: {
      async createMany({ data }) {
        let count = 0
        for (const o of data) if (!obs.some((x) => mesmaChave(x, o))) { obs.push(o); count++ }
        return { count }
      },
    },
  }
  return { db, runs, obs }
}
// Compara o run sem a mobilidade e sem tempos medidos (tempoMs e completedAt variam entre execuções).
const semMob = (r: Record<string, any>) => {
  const { mobilityFrame, sources, completedAt, ...resto } = r; void mobilityFrame; void sources; void completedAt
  const c = JSON.parse(JSON.stringify(resto))
  if (c.metrics?.execucao) delete c.metrics.execucao.tempoMs
  return c
}

describe('mobilidade no job de ingestão', () => {
  it('fonte SMTR ok: grava só veículos do mapa, quadro separado, quadro principal inalterado', async () => {
    const com = banco(), sem = banco()
    const a = await executar(com.db, { agora: AGORA, f: fetchCom('ok'), mobilidade: true })
    const b = await executar(sem.db, { agora: AGORA, f: fetchCom('ok'), mobilidade: false })
    expect(a.status).toBe(b.status)
    expect(a.novas).toBe(b.novas) // newObservations conta só OpenAQ/ONS
    expect(semMob(com.runs[0])).toEqual(semMob(sem.runs[0]))
    expect(com.runs[0].sources).toEqual(['openaq', 'ons', 'smtr'])
    expect(sem.runs[0].mobilityFrame).toBeUndefined()
    const q = com.runs[0].mobilityFrame
    expect(q.mapa.versao).toBe('mob-483-v0')
    expect(q.quadro.hashPcmSha256).toMatch(/^[0-9a-f]{64}$/)
    const smtr = com.obs.filter((o) => o.provider === 'smtr')
    expect(smtr.length).toBe(q.persistencia.novas)
    expect(smtr.every((o) => q.mapa.veiculos.includes(o.stationRef))).toBe(true)
    expect(JSON.stringify([com.runs, com.obs])).not.toMatch(/latitude|longitude/)
    expect(a.mobilidade).toMatchObject({ ok: true })
  })

  it('fonte SMTR fora do ar ou lenta: status, contagens, erros e quadro OpenAQ/ONS idênticos aos sem mobilidade', async () => {
    for (const modo of ['falha', 'lenta'] as const) {
      const com = banco(), sem = banco()
      const a = await executar(com.db, { agora: AGORA, f: fetchCom(modo), mobilidade: true })
      const b = await executar(sem.db, { agora: AGORA, f: fetchCom(modo), mobilidade: false })
      expect(a.status).toBe(b.status)
      expect(a.rejeitadas).toEqual(b.rejeitadas)
      expect(semMob(com.runs[0])).toEqual(semMob(sem.runs[0]))
      expect(com.runs[0].errorDetail ?? '').not.toMatch(/smtr|SMTR/)
      expect(com.runs[0].mobilityFrame).toMatchObject({ quadro: null, fonte: { ok: false } })
      expect(a.mobilidade).toMatchObject({ ok: false })
      expect(com.obs.some((o) => o.provider === 'smtr')).toBe(false)
    }
  }, 20_000)

  // R01: limite HTTP (SMTR_TIMEOUT_MS) ≠ duração incremental do job. Aqui se mede
  // a duração incremental total: job com mobilidade menos job sem mobilidade, com
  // as mesmas respostas de OpenAQ/ONS, nos três estados da fonte SMTR.
  it('duração incremental do job < 2 s com a SMTR ok, indisponível e lenta (timeout HTTP de 1,5 s)', async () => {
    expect(SMTR_TIMEOUT_MS).toBe(1_500)
    const duracao = async (mob: boolean, modo: 'ok' | 'falha' | 'lenta') => {
      const t0 = performance.now()
      await executar(banco().db, { agora: AGORA, f: fetchCom(modo), mobilidade: mob })
      return performance.now() - t0
    }
    const medidas: Record<string, number> = {}
    for (const modo of ['ok', 'falha', 'lenta'] as const) {
      await duracao(true, modo) // aquecimento, descartado
      const inc: number[] = []
      for (let i = 0; i < 3; i++) inc.push((await duracao(true, modo)) - (await duracao(false, modo)))
      medidas[modo] = Math.max(...inc)
    }
    console.log('EVIDENCIA_DT02_DURACAO_INCREMENTAL_MS ' + JSON.stringify(medidas))
    expect(medidas.ok).toBeLessThan(2_000)
    expect(medidas.falha).toBeLessThan(2_000)
    expect(medidas.lenta).toBeGreaterThanOrEqual(SMTR_TIMEOUT_MS - 50) // a fonte lenta de fato esgota o timeout
    expect(medidas.lenta).toBeLessThan(2_000)
  }, 60_000)

  it('LIVE_MOBILIDADE é opt-in: ausente ou 0 desativa; só 1 ativa', () => {
    expect(mobilidadeAtiva({})).toBe(false)
    expect(mobilidadeAtiva({ LIVE_MOBILIDADE: '0' })).toBe(false)
    expect(mobilidadeAtiva({ LIVE_MOBILIDADE: 'true' })).toBe(false)
    expect(mobilidadeAtiva({ LIVE_MOBILIDADE: '1' })).toBe(true)
  })

  it('sem a flag, o job não consulta a SMTR nem grava mobilityFrame', async () => {
    const urls: string[] = []
    const f = (async (u: string, i?: RequestInit) => { urls.push(String(u)); return fetchCom('ok')(u, i) }) as unknown as Fetch
    const { db, runs } = banco()
    const anterior = process.env.LIVE_MOBILIDADE
    delete process.env.LIVE_MOBILIDADE
    try { await executar(db, { agora: AGORA, f }) } finally { if (anterior !== undefined) process.env.LIVE_MOBILIDADE = anterior }
    expect(urls.some((u) => u.includes('its.mobilidade.rio'))).toBe(false)
    expect(runs[0].sources).toEqual(['openaq', 'ons'])
    expect(runs[0].mobilityFrame).toBeUndefined()
  })

  // R05: a retenção roda no slot cheio com a mobilidade desligada, com a SMTR fora do ar e com ela ok.
  it('retenção de 30 dias independe da flag e do sucesso da coleta SMTR; OpenAQ/ONS preservados', async () => {
    const slotCheio = new Date('2026-12-13T15:00:00Z')
    for (const caso of [{ mob: false, modo: 'ok' }, { mob: true, modo: 'falha' }, { mob: true, modo: 'lenta' }, { mob: true, modo: 'ok' }] as const) {
      const { db, obs } = banco()
      const velho = new Date(slotCheio.getTime() - 31 * 86_400_000)
      obs.push({ provider: 'smtr', sensorRef: 'smtr:X:velocidade', observedAt: velho }, { provider: 'ons', sensorRef: 'ons:SIN:val_carga', observedAt: velho })
      const chamadas: string[] = []
      const dbRet = {
        ...db,
        liveObservation: { ...db.liveObservation, async deleteMany({ where }: any) {
          chamadas.push('deleteMany')
          const antes = obs.length
          for (let i = obs.length - 1; i >= 0; i--) if (obs[i].provider === where.provider && obs[i].observedAt < where.observedAt.lt) obs.splice(i, 1)
          return { count: antes - obs.length }
        } },
        liveRun: { ...db.liveRun, async updateMany() { chamadas.push('updateMany'); return { count: 0 } } },
      }
      const r = await executar(dbRet, { agora: new Date(slotCheio.getTime() + 20_000), f: fetchCom(caso.modo), mobilidade: caso.mob })
      expect(chamadas).toEqual(['deleteMany', 'updateMany'])
      expect(r.retencaoMobilidade).toMatchObject({ observacoesApagadas: 1 })
      expect(obs.map((o) => o.provider)).toContain('ons')
      expect(obs.some((o) => o.provider === 'smtr' && +o.observedAt === +velho)).toBe(false)
    }
  }, 20_000)

  it('falha da retenção não derruba o run nem muda o status', async () => {
    const { db, runs } = banco()
    const dbRet = { ...db,
      liveObservation: { ...db.liveObservation, async deleteMany(): Promise<{ count: number }> { throw new Error('banco ocupado') } },
      liveRun: { ...db.liveRun, async updateMany() { return { count: 0 } } } }
    const r = await executar(dbRet, { agora: new Date('2026-12-13T15:00:20Z'), f: fetchCom('ok'), mobilidade: false })
    expect(r.status).not.toBe('failed')
    expect(r.retencaoMobilidade).toMatchObject({ erro: 'retenção: banco ocupado' })
    expect(runs[0].status).toBe(r.status)
  })
})
