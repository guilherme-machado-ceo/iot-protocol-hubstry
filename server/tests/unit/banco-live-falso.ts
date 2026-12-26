// Banco em memória para a ingestão do Nautam Live. Aplica as mesmas regras do
// PostgreSQL que o job usa: chaves únicas, condição do UPDATE e volta atrás da transação.
import type { BancoLiveCompleto } from '../../src/live/ingestao'

type Linha = Record<string, any>
const igual = (a: unknown, b: unknown) => (a instanceof Date && b instanceof Date ? a.getTime() === b.getTime() : a === b)

function casa(r: Linha, where: Linha): boolean {
  return Object.entries(where).every(([k, v]) => {
    if (k === 'OR') return (v as Linha[]).some((w) => casa(r, w))
    if (v && typeof v === 'object' && 'lt' in v) return r[k] < v.lt
    return igual(r[k], v)
  })
}
const chaveUnica = (o: Linha) => `${o.provider}|${o.sensorRef}|${+o.observedAt}`

export function bancoFalso() {
  const runs: Linha[] = []
  const obs: Linha[] = []
  const db: BancoLiveCompleto = {
    liveRun: {
      async create({ data }) {
        if (runs.some((r) => igual(r.slotUtc, data.slotUtc))) throw Object.assign(new Error('unique'), { code: 'P2002' })
        const r = { id: runs.length + 1, ...data }; runs.push(r); return r
      },
      async findUnique({ where }) { return (runs.find((r) => casa(r, where)) as { id: number; startedAt: Date }) ?? null },
      async updateMany({ where, data }) {
        const alvo = runs.filter((r) => casa(r, where)); alvo.forEach((r) => Object.assign(r, data)); return { count: alvo.length }
      },
    },
    liveObservation: {
      async createMany({ data }) {
        const novas = data.filter((o) => !obs.some((x) => chaveUnica(x) === chaveUnica(o))); obs.push(...novas); return { count: novas.length }
      },
    },
    async $transaction(f) {
      const antes = { runs: runs.map((r) => ({ ...r })), obs: [...obs] }
      try { return await f(db) } catch (err) {
        runs.splice(0, runs.length, ...antes.runs); obs.splice(0, obs.length, ...antes.obs); throw err
      }
    },
  }
  return { db, runs, obs }
}
