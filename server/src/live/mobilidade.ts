// Quadro lógico experimental de mobilidade (NAUTAM-DT-02).
// Reutiliza o motor HPM-D48 do Nautam Live sem alterá-lo: mesmo perfil (48 kHz,
// 480 amostras, f0 6 kHz, 12 canais, PCM de 16 bits), mesma normalização, mesmo
// canal emulado, mesmo receptor Goertzel. O quadro é separado do quadro
// OpenAQ/ONS, tem mapa de canais próprio e semente própria. Não há multiplexação.
//
// Canal i ↔ MAPA_MOBILIDADE.veiculos[i]. Veículo ausente, antigo ou inválido não
// gera tom (amplitude nula); veículo parado gera tom no piso 0,10. Assim "parado"
// e "ausente" continuam distinguíveis e nenhum canal se desloca.
import { createHash } from 'node:crypto'
import { Prisma } from '@prisma/client'
import { channelTable } from '../protocol/h16'
import {
  PERFIL, QUADRO, DF, SNR_OPERACIONAL_DB, BINS, normalizar, desnormalizar, sementeDe, transmitir,
  receptorHpm, decodificadorCego, contar, taxa, baselineMqtt, FAIXAS,
} from './protocolo'
import { LICENCA_SMTR, MAPA_MOBILIDADE, RETENCAO_MOBILIDADE_DIAS, SMTR_FICHA, UNIDADE_VELOCIDADE } from './config'
import type { Observacao } from './tipos'
import type { LeituraSmtr, ResultadoSmtr } from './smtr'

const CANAIS = channelTable(QUADRO.f0)
export const DECLARACAO_MOBILIDADE =
  'espelho digital operacional (digital shadow), etapa experimental de um futuro gêmeo digital; canal emulado; sem atuação sobre os veículos'

export type EstadoCanal = 'observado' | 'antigo' | 'ausente'

type Mapa = { versao: string; status: string; servico: string; veiculos: readonly string[] }

// Só os veículos do mapa viram observação persistida (minimização). Sem coordenadas.
export function observacoesMobilidade(res: ResultadoSmtr, mapa: Mapa = MAPA_MOBILIDADE): Observacao[] {
  const ids = new Set(mapa.veiculos)
  return res.leituras.filter((l) => ids.has(l.idVeiculo) && !l.antiga).map((l) => ({
    provider: 'smtr', stationRef: l.idVeiculo, sensorRef: `smtr:${l.idVeiculo}:velocidade`,
    parameter: 'velocidade', value: l.velocidade, unit: UNIDADE_VELOCIDADE.unidade, observedAt: l.observedAt,
    locality: `Rio de Janeiro — serviço ${mapa.servico}`, ...LICENCA_SMTR, sourceUrl: SMTR_FICHA,
  }))
}

type Rx = ReturnType<typeof receptorHpm>[number]
type CanalEntrada = { i: number; id: string; l: LeituraSmtr | null; estado: EstadoCanal; amplitude: number | null; saturado: boolean }

function entradaCanal(id: string, i: number, porId: Map<string, LeituraSmtr>): CanalEntrada {
  const l = porId.get(id) ?? null
  const estado: EstadoCanal = !l ? 'ausente' : l.antiga ? 'antigo' : 'observado'
  const n = l && estado === 'observado' ? normalizar(l.velocidade, 'velocidade', UNIDADE_VELOCIDADE.unidade) : null
  return { i, id, l, estado, amplitude: n?.amplitude ?? null, saturado: n?.clipped ?? false }
}

// Campos da observação (nulos se o veículo não foi visto).
function camposObservacao(l: LeituraSmtr | null) {
  if (!l) {
    return { velocidadeObservada: null, observedAt: null, datetimeServidor: null, fornecedor: null, fornecedoresNoInstante: null,
      divergenciaVelocidade: null, latenciaFonteS: null, idadeIngestaoS: null }
  }
  return { velocidadeObservada: l.velocidade, observedAt: l.observedAt.toISOString(), datetimeServidor: l.datetimeServidor?.toISOString() ?? null,
    fornecedor: l.fornecedor, fornecedoresNoInstante: l.fornecedoresNoInstante, divergenciaVelocidade: l.divergenciaVelocidade,
    latenciaFonteS: l.latenciaFonteS, idadeIngestaoS: Math.round(l.idadeIngestaoS * 10) / 10 }
}

// Erro do protocolo: contra o valor representável (já limitado à faixa).
// Erro total: contra o valor observado; difere só quando há saturação.
function errosReconstrucao(c: CanalEntrada, r: Rx) {
  if (c.amplitude == null || !r.presente || !c.l) return { velocidadeReconstruida: null, erroProtocolo: null, erroTotal: null }
  const { min, max } = FAIXAS.velocidade
  const v = desnormalizar(r.amplitude, 'velocidade')
  return { velocidadeReconstruida: v, erroProtocolo: Math.abs(v - Math.min(max, Math.max(min, c.l.velocidade))), erroTotal: Math.abs(v - c.l.velocidade) }
}

function linhaCanal(c: CanalEntrada, r: Rx) {
  return {
    canal: CANAIS[c.i].id, razao: CANAIS[c.i].ratio, idVeiculo: c.id, estado: c.estado,
    ...camposObservacao(c.l),
    amplitudeEnviada: c.amplitude, amplitudeRecebida: r.amplitude, presente: r.presente,
    ...errosReconstrucao(c, r),
    saturado: c.saturado,
  }
}
type Linha = ReturnType<typeof linhaCanal>

const media = (xs: number[]) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null)
const conte = (linhas: Linha[], estado: EstadoCanal) => linhas.filter((x) => x.estado === estado).length

function metricasQuadro(linhas: Linha[], conta: ReturnType<typeof contar>, cego: ReturnType<typeof decodificadorCego>) {
  const comErro = linhas.filter((x) => x.erroProtocolo != null && x.amplitudeEnviada != null)
  const erros = comErro.map((x) => x.erroProtocolo as number)
  return {
    canaisNoMapa: linhas.length, observados: conte(linhas, 'observado'), antigos: conte(linhas, 'antigo'), ausentes: conte(linhas, 'ausente'),
    saturados: linhas.filter((x) => x.saturado).length,
    ...conta, recall: taxa(conta.tp, conta.fn), precisao: taxa(conta.tp, conta.fp),
    maeAmplitude: media(comErro.map((x) => Math.abs(x.amplitudeRecebida - (x.amplitudeEnviada as number)))),
    maeVelocidade: media(erros),
    maxErroVelocidade: erros.length ? Math.max(...erros) : null,
    decodificadorCego: { canaisAchados: cego.achados.filter(Boolean).length, picosTotais: cego.picosTotais, falsos: cego.falsos },
  }
}

const descreverMapa = (mapa: Mapa) => ({ versao: mapa.versao, status: mapa.status, servico: mapa.servico, veiculos: [...mapa.veiculos] })
const atribuicaoFonte = { ...LICENCA_SMTR, sourceUrl: SMTR_FICHA }

function hashPcm(pcm: Int16Array): string {
  return createHash('sha256').update(Buffer.from(pcm.buffer, pcm.byteOffset, pcm.byteLength)).digest('hex')
}

export function executarQuadroMobilidade(res: ResultadoSmtr, slotIso: string, mapa: Mapa = MAPA_MOBILIDADE) {
  if (mapa.veiculos.length > CANAIS.length) throw new Error('mapa de mobilidade com mais veículos que canais')
  const porId = new Map<string, LeituraSmtr>(res.leituras.map((l) => [l.idVeiculo, l]))
  const entradas = mapa.veiculos.map((id, i) => entradaCanal(id, i, porId))
  // Canais além do mapa ficam vazios e contam como falso positivo se detectados.
  const amplitudes = CANAIS.map((_, i) => entradas[i]?.amplitude ?? null)

  const semente = sementeDe(`mobilidade:${mapa.versao}:${slotIso}`)
  const t0 = performance.now()
  const tx = transmitir(amplitudes, SNR_OPERACIONAL_DB, semente)
  const rx = receptorHpm(tx.y)
  const cego = decodificadorCego(tx.y)
  const tempoMs = performance.now() - t0

  const linhas = entradas.map((c) => linhaCanal(c, rx[c.i]))
  const leiturasMqtt = linhas.filter((x) => x.estado === 'observado').map((x) => ({
    chave: `smtr:${x.idVeiculo}:velocidade`, valor: x.velocidadeObservada as number, unidade: UNIDADE_VELOCIDADE.unidade, instante: x.observedAt as string,
  }))

  return {
    declaracao: DECLARACAO_MOBILIDADE,
    mapa: descreverMapa(mapa),
    unidade: UNIDADE_VELOCIDADE,
    faixa: { parametro: 'velocidade', ...FAIXAS.velocidade, normalizacao: 'a = 0,1 + 0,9 × clamp(v/100, 0, 1)' },
    fonte: {
      ok: res.ok, erro: res.erro, minutoConsultado: res.minutoConsultado, coletadoEm: res.coletadoEm, duracaoMs: res.duracaoMs,
      paginas: res.paginas, provedores: res.provedores, registros: res.registros, veiculosNaLinha: res.veiculosNaLinha,
      rejeitadas: res.rejeitadas, divergencias: res.divergencias, ...atribuicaoFonte,
    },
    quadro: {
      perfil: PERFIL, ...QUADRO, resolucaoHz: DF, binsInteiros: BINS.every((k) => Number.isInteger(k)), pcmBits: 16,
      semente: String(semente), snrSolicitadoDb: SNR_OPERACIONAL_DB, snrMedidoDb: tx.snrMedidoDb,
      picoDbfs: tx.picoDbfs, fatorCristaDb: tx.fatorCristaDb, clippingTx: tx.clippingTx, clippingRx: tx.clippingRx,
      hashPcmSha256: hashPcm(tx.pcm), tempoMs,
    },
    canais: linhas,
    metricas: metricasQuadro(linhas, contar(amplitudes, rx.map((x) => x.presente)), cego),
    mqttBaseline: baselineMqtt(leiturasMqtt, 'nautam/live/mobilidade'),
  }
}

// Registro de execução quando a fonte falha: sem quadro, com o motivo.
export function quadroIndisponivel(res: ResultadoSmtr, mapa: Mapa = MAPA_MOBILIDADE) {
  return {
    declaracao: DECLARACAO_MOBILIDADE,
    mapa: descreverMapa(mapa),
    unidade: UNIDADE_VELOCIDADE,
    fonte: { ok: false, erro: res.erro, minutoConsultado: res.minutoConsultado, coletadoEm: res.coletadoEm, duracaoMs: res.duracaoMs, ...atribuicaoFonte },
    quadro: null, canais: [], metricas: null,
  }
}

// Retenção de 30 dias, restrita à mobilidade: apaga observações SMTR e anula
// LiveRun.mobilityFrame antigos. Não toca em OpenAQ, ONS nem nos quadros existentes.
export interface BancoRetencao {
  liveObservation: { deleteMany(a: { where: Prisma.LiveObservationWhereInput }): Promise<{ count: number }> }
  liveRun: { updateMany(a: { where: Prisma.LiveRunWhereInput; data: Prisma.LiveRunUpdateManyMutationInput }): Promise<{ count: number }> }
}
export async function aplicarRetencaoMobilidade(db: BancoRetencao, agora: Date) {
  const limite = new Date(agora.getTime() - RETENCAO_MOBILIDADE_DIAS * 86_400_000)
  const obs = await db.liveObservation.deleteMany({ where: { provider: 'smtr', observedAt: { lt: limite } } })
  const quadros = await db.liveRun.updateMany({ where: { slotUtc: { lt: limite }, mobilityFrame: { not: Prisma.DbNull } }, data: { mobilityFrame: Prisma.DbNull } })
  return { limite: limite.toISOString(), observacoesApagadas: obs.count, quadrosAnulados: quadros.count }
}
