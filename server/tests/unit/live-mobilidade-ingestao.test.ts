// NAUTAM-DT-02 — isolamento da mobilidade no job de ingestão.
// OpenAQ/ONS com as mesmas respostas simuladas de live.test.ts; SMTR com fixture
// real (precisão geográfica reduzida) ou com falha.
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { executar, mobilidadeAtiva, type BancoLive } from '../../src/live/ingestao'
import type { Fetch } from '../../src/live/tipos'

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
      const t0 = Date.now()
      const a = await executar(com.db, { agora: AGORA, f: fetchCom(modo), mobilidade: true })
      const dur = Date.now() - t0
      const b = await executar(sem.db, { agora: AGORA, f: fetchCom(modo), mobilidade: false })
      expect(a.status).toBe(b.status)
      expect(a.rejeitadas).toEqual(b.rejeitadas)
      expect(semMob(com.runs[0])).toEqual(semMob(sem.runs[0]))
      expect(com.runs[0].errorDetail ?? '').not.toMatch(/smtr|SMTR/)
      expect(com.runs[0].mobilityFrame).toMatchObject({ quadro: null, fonte: { ok: false } })
      expect(a.mobilidade).toMatchObject({ ok: false })
      expect(com.obs.some((o) => o.provider === 'smtr')).toBe(false)
      if (modo === 'lenta') expect(dur).toBeLessThan(5_000 + 1_500) // limitado pelo timeout da SMTR
    }
  }, 20_000)

  it('LIVE_MOBILIDADE=0 desliga a mobilidade sem mudar código; padrão ligado', () => {
    expect(mobilidadeAtiva({})).toBe(true)
    expect(mobilidadeAtiva({ LIVE_MOBILIDADE: '0' })).toBe(false)
  })
})
