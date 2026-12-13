// Job de ingestão do Nautam Live (E1). Uma execução por intervalo de 5 min:
// reivindica o slot (único no banco), coleta as fontes, grava só leituras novas
// e registra o resultado. Execuções concorrentes no mesmo slot não duplicam.
import { coletarOpenAQ } from './openaq'
import { coletarONS } from './ons'
import { coletarSMTR, type ResultadoSmtr } from './smtr'
import { aplicarRetencaoMobilidade, executarQuadroMobilidade, observacoesMobilidade, quadroIndisponivel, type BancoRetencao } from './mobilidade'
import { executarProtocolo, chaveDe } from './protocolo'
import { IDADE_MAXIMA_H, idadeHoras } from './config'
import type { Fetch, Observacao, ResultadoFonte } from './tipos'

export const MINUTOS_SLOT = 5

export function slotDe(d: Date): Date {
  const ms = MINUTOS_SLOT * 60_000
  return new Date(Math.floor(d.getTime() / ms) * ms)
}

export interface BancoLive {
  liveRun: {
    create(a: { data: { slotUtc: Date; status: string; sources: string[] } }): Promise<{ id: number }>
    update(a: { where: { id: number }; data: Record<string, unknown> }): Promise<unknown>
  }
  liveObservation: {
    createMany(a: { data: (Observacao & { firstRunId: number })[]; skipDuplicates: boolean }): Promise<{ count: number }>
  }
}
// Retenção da mobilidade: opcional, para o job funcionar com bancos que não a implementam.
export type BancoLiveCompleto = {
  liveRun: BancoLive['liveRun'] & Partial<BancoRetencao['liveRun']>
  liveObservation: BancoLive['liveObservation'] & Partial<BancoRetencao['liveObservation']>
}

export interface Resumo {
  slot: string
  status: 'succeeded' | 'no_new_data' | 'failed' | 'slot_ocupado'
  runId?: number
  coletadas: number
  novas: number
  rejeitadas: { ref: string; motivo: string }[]
  protocolo?: Record<string, unknown> | null
  mobilidade?: Record<string, unknown> | null
  retencaoMobilidade?: Record<string, unknown> | null
}

// Mobilidade experimental é opt-in (R02): só LIVE_MOBILIDADE=1 ativa.
// Ausente, 0 ou qualquer outro valor: desativada.
export function mobilidadeAtiva(env = process.env): boolean {
  return env.LIVE_MOBILIDADE === '1'
}

function slotOcupado(err: unknown): boolean {
  return typeof err === 'object' && err !== null && (err as { code?: string }).code === 'P2002'
}

export async function executar(
  db: BancoLiveCompleto,
  opts: { agora?: Date; slot?: Date; chaveOpenAQ?: string; f?: Fetch; mobilidade?: boolean } = {},
): Promise<Resumo> {
  const slot = opts.slot ?? slotDe(opts.agora ?? new Date())
  const base = { slot: slot.toISOString(), coletadas: 0, novas: 0, rejeitadas: [] as Resumo['rejeitadas'] }

  const mob = opts.mobilidade ?? mobilidadeAtiva()
  let runId: number
  try {
    runId = (await db.liveRun.create({ data: { slotUtc: slot, status: 'running', sources: fontesDoRun(mob) } })).id
  } catch (err) {
    if (slotOcupado(err)) return { ...base, status: 'slot_ocupado' }
    throw err
  }

  try {
    const f = opts.f ?? fetch
    // Retenção (R05): independe da flag e do sucesso da coleta SMTR; nunca lança exceção.
    const pRetencao = retencaoHoraria(db, slot, opts.agora ?? new Date())
    // SMTR em paralelo e isolada: nunca lança exceção e não entra no status do run.
    const pSmtr = iniciarSmtr(mob, f, opts.agora)
    const resultados = await coletarFontesPrincipais(f, opts)
    const smtr = await pSmtr

    const agora = opts.agora ?? new Date()
    const rejeitadas = resultados.flatMap((r) => r.rejeitadas)
    // Leituras antigas demais não entram no quadro nem no banco (a fonte pode
    // devolver a última medição de uma estação parada há anos).
    const obs = resultados.flatMap((r) => r.observacoes).filter((o) => {
      const h = idadeHoras(o.observedAt, agora)
      if (h <= IDADE_MAXIMA_H[o.provider]) return true
      rejeitadas.push({ ref: chaveDe(o), motivo: `leitura antiga: ${Math.round(h)} h (limite ${IDADE_MAXIMA_H[o.provider]} h)` })
      return false
    })
    const count = await gravarObservacoes(db, obs, runId)
    const status = obs.length === 0 ? 'failed' : count === 0 ? 'no_new_data' : 'succeeded'
    const maisRecente = obs.reduce<Date | null>((m, o) => (!m || o.observedAt > m ? o.observedAt : m), null)
    // E2: as leituras do slot (novas ou repetidas) passam pelo protocolo Nautam.
    const protocolo = obs.length ? executarProtocolo(obs, slot.toISOString()) : null
    const mobilidade = await processarMobilidade({ db, smtr, runId, slot })
    const retencao = await pRetencao

    await db.liveRun.update({
      where: { id: runId },
      data: {
        status, newObservations: count, sourceObservedAt: maisRecente, completedAt: new Date(),
        ...(protocolo ?? {}),
        ...camposMobilidade(mobilidade),
        errorCode: obs.length === 0 ? 'sem_dados' : null,
        errorDetail: rejeitadas.length ? JSON.stringify(rejeitadas).slice(0, 2000) : null,
      },
    })
    return { ...base, status, runId, coletadas: obs.length, novas: count, rejeitadas,
      mobilidade: resumoMobilidade(mobilidade), retencaoMobilidade: retencao, protocolo: resumoProtocolo(protocolo) }
  } catch (err) {
    await db.liveRun.update({
      where: { id: runId },
      data: { status: 'failed', completedAt: new Date(), errorCode: 'excecao', errorDetail: String(err).slice(0, 2000) },
    })
    throw err
  }
}

const FONTES = ['openaq', 'ons'] as const
const fontesDoRun = (mob: boolean) => (mob ? [...FONTES, 'smtr'] : [...FONTES])

// SMTR em paralelo e isolada: a promessa nunca rejeita.
function iniciarSmtr(mob: boolean, f: Fetch, agora?: Date): Promise<ResultadoSmtr | null> {
  if (!mob) return Promise.resolve(null)
  return coletarSMTR(f, agora ?? new Date()).catch(() => null)
}

type Mobilidade = Awaited<ReturnType<typeof processarMobilidade>>
const camposMobilidade = (m: Mobilidade) => (m ? { mobilityFrame: m.quadro } : {})
const resumoMobilidade = (m: Mobilidade) => (m ? m.resumo : null)

async function coletarFontesPrincipais(f: Fetch, opts: { agora?: Date; chaveOpenAQ?: string }): Promise<ResultadoFonte[]> {
  const openaq: ResultadoFonte = opts.chaveOpenAQ
    ? await coletarOpenAQ(opts.chaveOpenAQ, f)
    : { fonte: 'openaq', observacoes: [], rejeitadas: [{ ref: 'openaq', motivo: 'OPENAQ_API_KEY ausente' }] }
  return [openaq, await coletarONS(f, opts.agora ?? new Date())]
}

function resumoProtocolo(protocolo: ReturnType<typeof executarProtocolo> | null) {
  if (!protocolo) return null
  const { execucao, varredura } = protocolo.metrics
  return { recall: execucao.recall, precisao: execucao.precisao, maeAmplitude: execucao.maeAmplitude,
    snrMedidoDb: protocolo.measuredSnrDb, menorSnrTestadaDb: varredura.menorSnrTestadaDb }
}

async function gravarObservacoes(db: BancoLiveCompleto, obs: Observacao[], runId: number): Promise<number> {
  if (!obs.length) return 0
  return (await db.liveObservation.createMany({ data: obs.map((o) => ({ ...o, firstRunId: runId })), skipDuplicates: true })).count
}

// Retenção uma vez por hora (slot cheio), só se o banco a implementa. Roda com a
// mobilidade ligada ou desligada e com a SMTR fora do ar; erro fica registrado aqui.
async function retencaoHoraria(db: BancoLiveCompleto, slot: Date, agora: Date): Promise<Record<string, unknown> | null> {
  const implementa = Boolean(db.liveObservation.deleteMany && db.liveRun.updateMany)
  if (slot.getUTCMinutes() !== 0 || !implementa) return null
  try {
    return await aplicarRetencaoMobilidade(db as BancoRetencao, agora)
  } catch (err) {
    return { erro: `retenção: ${err instanceof Error ? err.message : String(err)}`.slice(0, 200) }
  }
}

// Grava as observações dos veículos do mapa e monta o quadro de mobilidade.
// Qualquer erro aqui fica restrito à mobilidade.
async function processarMobilidade(c: { db: BancoLiveCompleto; smtr: ResultadoSmtr | null; runId: number; slot: Date }) {
  const { db, smtr, runId, slot } = c
  if (!smtr) return null
  if (!smtr.ok) return { quadro: quadroIndisponivel(smtr), resumo: { ok: false, erro: smtr.erro } }
  try {
    const count = await gravarObservacoes(db, observacoesMobilidade(smtr), runId)
    const q = executarQuadroMobilidade(smtr, slot.toISOString())
    const quadro = { ...q, persistencia: { novas: count } }
    const m = q.metricas
    return { quadro, resumo: { ok: true, observados: m.observados, novas: count, recall: m.recall, precisao: m.precisao, maeVelocidade: m.maeVelocidade, tempoMs: q.quadro.tempoMs } }
  } catch (err) {
    const erro = `mobilidade: ${err instanceof Error ? err.message : String(err)}`.slice(0, 200)
    return { quadro: { ...quadroIndisponivel({ ...smtr, erro }) }, resumo: { ok: false, erro } }
  }
}
