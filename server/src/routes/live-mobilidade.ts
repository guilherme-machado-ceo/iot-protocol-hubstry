// Seção experimental de mobilidade do endpoint público (NAUTAM-DT-02).
// Lista branca de campos do quadro mais recente. Nunca expõe coordenadas (o
// quadro não as guarda) nem o corpo bruto da fonte.
import { SMTR_IDADE_MAXIMA_S } from '../live/config'

export const MINUTOS_DESATUALIZADO_MOBILIDADE = 15

type QuadroMob = {
  declaracao: string; mapa: { versao: string; status: string; servico: string; veiculos: string[] }
  unidade: { unidade: string; status: string }; faixa?: Record<string, unknown>
  fonte?: Record<string, unknown>; quadro: Record<string, unknown> | null
  canais?: Record<string, unknown>[]; metricas: Record<string, unknown> | null; mqttBaseline?: Record<string, unknown>
}
const CAMPOS_CANAL = ['canal', 'razao', 'idVeiculo', 'estado', 'velocidadeObservada', 'observedAt', 'datetimeServidor', 'fornecedor',
  'latenciaFonteS', 'idadeIngestaoS', 'amplitudeEnviada', 'amplitudeRecebida', 'presente', 'velocidadeReconstruida', 'erroProtocolo', 'erroTotal', 'saturado'] as const
const CAMPOS_FONTE = ['ok', 'erro', 'minutoConsultado', 'coletadoEm', 'registros', 'veiculosNaLinha', 'rejeitadas', 'divergencias',
  'licenseName', 'licenseUrl', 'attribution', 'sourceUrl'] as const
const CAMPOS_QUADRO = ['perfil', 'f0', 'sampleRate', 'n', 'pcmBits', 'semente', 'snrSolicitadoDb', 'snrMedidoDb', 'picoDbfs',
  'fatorCristaDb', 'clippingTx', 'clippingRx', 'hashPcmSha256', 'tempoMs'] as const

const escolher = (o: Record<string, unknown>, ks: readonly string[]) => Object.fromEntries(ks.map((k) => [k, o[k] ?? null]))

// Idade na apresentação: calculada agora, a partir do instante do veículo.
function canalPublico(c: Record<string, unknown>, agora: Date) {
  const t = typeof c.observedAt === 'string' ? new Date(c.observedAt).getTime() : NaN
  return { ...escolher(c, CAMPOS_CANAL), idadeApresentacaoS: Number.isFinite(t) ? Math.round((agora.getTime() - t) / 1000) : null }
}

export function mobilidadePublica(run: { slotUtc: Date; mobilityFrame?: unknown } | null, agora = new Date()) {
  const q = run?.mobilityFrame as QuadroMob | null | undefined
  if (!run || !q || typeof q !== 'object') return null
  return {
    declaracao: q.declaracao,
    slotUtc: run.slotUtc,
    desatualizado: agora.getTime() - run.slotUtc.getTime() > MINUTOS_DESATUALIZADO_MOBILIDADE * 60_000,
    limiteIdadeObservacaoS: SMTR_IDADE_MAXIMA_S,
    mapa: q.mapa, unidade: q.unidade, faixa: q.faixa ?? null,
    fonte: escolher(q.fonte ?? {}, CAMPOS_FONTE),
    quadro: q.quadro && escolher(q.quadro, CAMPOS_QUADRO),
    canais: (q.canais ?? []).map((c) => canalPublico(c, agora)),
    metricas: q.metricas,
    mqtt: q.mqttBaseline ?? null,
  }
}
