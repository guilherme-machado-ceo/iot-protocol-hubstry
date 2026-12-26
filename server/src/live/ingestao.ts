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
// Uma execução leva segundos. Passado este prazo em "running", ela é dada como
// interrompida e o slot pode ser retomado.
export const PRAZO_EXECUCAO_MS = 10 * 60_000

export function slotDe(d: Date): Date {
  const ms = MINUTOS_SLOT * 60_000
  return new Date(Math.floor(d.getTime() / ms) * ms)
}

export interface BancoLive {
  liveRun: {
    create(a: { data: { slotUtc: Date; status: string; sources: string[]; startedAt: Date } }): Promise<{ id: number }>
    findUnique(a: { where: { slotUtc: Date } }): Promise<{ id: number; startedAt: Date } | null>
    updateMany(a: { where: Record<string, unknown>; data: Record<string, unknown> }): Promise<{ count: number }>
  }
  liveObservation: {
    createMany(a: { data: (Observacao & { firstRunId: number })[]; skipDuplicates: boolean }): Promise<{ count: number }>
  }
}
// Retenção da mobilidade: opcional, para o job funcionar com bancos que não a implementam.
export type BancoLiveCompleto = {
  liveRun: BancoLive['liveRun']
  liveObservation: BancoLive['liveObservation'] & Partial<BancoRetencao['liveObservation']>
  $transaction<T>(f: (tx: BancoLive) => Promise<T>): Promise<T>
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

interface Reserva { id: number; startedAt: Date }

// Reserva o slot. Se ele já existe, retoma só o que falhou ou ficou preso; a
// condição vai no próprio UPDATE, então duas tentativas simultâneas não o levam juntas.
async function reservarSlot(db: BancoLive, slot: Date, sources: string[]): Promise<Reserva | null> {
  const startedAt = new Date()
  try {
    const { id } = await db.liveRun.create({ data: { slotUtc: slot, status: 'running', sources, startedAt } })
    return { id, startedAt }
  } catch (err) {
    if (!slotOcupado(err)) throw err
  }
  const preso = new Date(startedAt.getTime() - PRAZO_EXECUCAO_MS)
  const { count } = await db.liveRun.updateMany({
    where: { slotUtc: slot, OR: [{ status: 'failed' }, { status: 'running', startedAt: { lt: preso } }] },
    data: { status: 'running', sources, startedAt, completedAt: null, errorCode: null, errorDetail: null },
  })
  if (count === 0) return null
  const run = await db.liveRun.findUnique({ where: { slotUtc: slot } })
  return run && run.startedAt.getTime() === startedAt.getTime() ? { id: run.id, startedAt } : null
}

// Fecha a execução só se a reserva ainda for desta tentativa: uma execução lenta,
// já retomada por outra, não sobrescreve o resultado da nova.
async function fechar(db: BancoLive, r: Reserva, data: Record<string, unknown>): Promise<void> {
  const { count } = await db.liveRun.updateMany({
    where: { id: r.id, status: 'running', startedAt: r.startedAt }, data: { ...data, completedAt: new Date() },
  })
  if (count === 0) throw new Error('slot retomado por outra execução')
}

// Trava a linha da execução até o fim da transação e confere que a reserva ainda é
// desta tentativa. Quem quiser retomar o slot espera, e quem o perdeu não grava nada.
async function exigirReserva(tx: BancoLive, r: Reserva): Promise<void> {
  const { count } = await tx.liveRun.updateMany({
    where: { id: r.id, status: 'running', startedAt: r.startedAt }, data: { status: 'running' },
  })
  if (count === 0) throw new Error('slot retomado por outra execução')
}

export async function executar(
  db: BancoLiveCompleto,
  opts: { agora?: Date; slot?: Date; chaveOpenAQ?: string; f?: Fetch; mobilidade?: boolean } = {},
): Promise<Resumo> {
  const slot = slotDe(opts.slot ?? opts.agora ?? new Date())
  const base = { slot: slot.toISOString(), coletadas: 0, novas: 0, rejeitadas: [] as Resumo['rejeitadas'] }

  const mob = opts.mobilidade ?? mobilidadeAtiva()
  const reserva = await reservarSlot(db, slot, fontesDoRun(mob))
  if (!reserva) return { ...base, status: 'slot_ocupado' }
  const runId = reserva.id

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
    const maisRecente = obs.reduce<Date | null>((m, o) => (!m || o.observedAt > m ? o.observedAt : m), null)
    // E2: as leituras do slot (novas ou repetidas) passam pelo protocolo Nautam.
    const protocolo = obs.length ? executarProtocolo(obs, slot.toISOString()) : null
    const mobilidade = await processarMobilidade({ db, smtr, reserva, slot })
    const retencao = await pRetencao

    // Leituras e fechamento numa só transação: ou os dois ficam, ou nenhum.
    // A mobilidade grava antes, em transação própria, para um erro dela não derrubar as
    // fontes principais. As duas conferem a reserva do slot antes de gravar.
    const { status, count } = await db.$transaction(async (tx) => {
      await exigirReserva(tx, reserva)
      const count = await gravarObservacoes(tx, obs, runId)
      const status = obs.length === 0 ? 'failed' as const : count === 0 ? 'no_new_data' as const : 'succeeded' as const
      await fechar(tx, reserva, {
        status, newObservations: count, sourceObservedAt: maisRecente,
        ...(protocolo ?? {}),
        ...camposMobilidade(mobilidade),
        errorCode: obs.length === 0 ? 'sem_dados' : null,
        errorDetail: rejeitadas.length ? JSON.stringify(rejeitadas).slice(0, 2000) : null,
      })
      return { status, count }
    })
    return { ...base, status, runId, coletadas: obs.length, novas: count, rejeitadas,
      mobilidade: resumoMobilidade(mobilidade), retencaoMobilidade: retencao, protocolo: resumoProtocolo(protocolo) }
  } catch (err) {
    // Se nem isto gravar, o slot fica em "running" e volta a valer após PRAZO_EXECUCAO_MS.
    await fechar(db, reserva, { status: 'failed', errorCode: 'excecao', errorDetail: String(err).slice(0, 2000) }).catch(() => undefined)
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
  const { execucao } = protocolo.metrics
  return { recall: execucao.recall, precisao: execucao.precisao, maeAmplitude: execucao.maeAmplitude,
    snrMedidoDb: protocolo.measuredSnrDb }
}

async function gravarObservacoes(db: BancoLive, obs: Observacao[], runId: number): Promise<number> {
  if (!obs.length) return 0
  return (await db.liveObservation.createMany({ data: obs.map((o) => ({ ...o, firstRunId: runId })), skipDuplicates: true })).count
}

// Retenção uma vez por hora (slot cheio), só se o banco a implementa. Roda com a
// mobilidade ligada ou desligada e com a SMTR fora do ar; erro fica registrado aqui.
async function retencaoHoraria(db: BancoLiveCompleto, slot: Date, agora: Date): Promise<Record<string, unknown> | null> {
  const implementa = Boolean(db.liveObservation.deleteMany)
  if (slot.getUTCMinutes() !== 0 || !implementa) return null
  try {
    return await aplicarRetencaoMobilidade(db as unknown as BancoRetencao, agora)
  } catch (err) {
    return { erro: `retenção: ${err instanceof Error ? err.message : String(err)}`.slice(0, 200) }
  }
}

// Grava as observações dos veículos do mapa e monta o quadro de mobilidade.
// Qualquer erro aqui fica restrito à mobilidade.
async function processarMobilidade(c: { db: BancoLiveCompleto; smtr: ResultadoSmtr | null; reserva: Reserva; slot: Date }) {
  const { db, smtr, reserva, slot } = c
  if (!smtr) return null
  if (!smtr.ok) return { quadro: quadroIndisponivel(smtr), resumo: { ok: false, erro: smtr.erro } }
  try {
    const count = await db.$transaction(async (tx) => {
      await exigirReserva(tx, reserva)
      return gravarObservacoes(tx, observacoesMobilidade(smtr), reserva.id)
    })
    const q = executarQuadroMobilidade(smtr, slot.toISOString())
    const quadro = { ...q, persistencia: { novas: count } }
    const m = q.metricas
    return { quadro, resumo: { ok: true, observados: m.observados, novas: count, recall: m.recall, precisao: m.precisao, maeVelocidade: m.maeVelocidade, tempoMs: q.quadro.tempoMs } }
  } catch (err) {
    const erro = `mobilidade: ${err instanceof Error ? err.message : String(err)}`.slice(0, 200)
    return { quadro: { ...quadroIndisponivel({ ...smtr, erro }) }, resumo: { ok: false, erro } }
  }
}
