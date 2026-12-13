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

export function executarQuadroMobilidade(res: ResultadoSmtr, slotIso: string, mapa: Mapa = MAPA_MOBILIDADE) {
  if (mapa.veiculos.length > CANAIS.length) throw new Error('mapa de mobilidade com mais veículos que canais')
  const porId = new Map<string, LeituraSmtr>(res.leituras.map((l) => [l.idVeiculo, l]))
  const faixa = FAIXAS.velocidade

  const canais = mapa.veiculos.map((id, i) => {
    const l = porId.get(id) ?? null
    const estado: EstadoCanal = !l ? 'ausente' : l.antiga ? 'antigo' : 'observado'
    const n = estado === 'observado' ? normalizar(l!.velocidade, 'velocidade', UNIDADE_VELOCIDADE.unidade) : null
    return { i, id, l, estado, amplitude: n?.amplitude ?? null, saturado: n?.clipped ?? false }
  })
  const amplitudes = CANAIS.map((_, i) => canais[i]?.amplitude ?? null)

  const semente = sementeDe(`mobilidade:${mapa.versao}:${slotIso}`)
  const t0 = performance.now()
  const tx = transmitir(amplitudes, SNR_OPERACIONAL_DB, semente)
  const rx = receptorHpm(tx.y)
  const cego = decodificadorCego(tx.y)
  const tempoMs = performance.now() - t0
  const hashPcm = createHash('sha256').update(Buffer.from(tx.pcm.buffer, tx.pcm.byteOffset, tx.pcm.byteLength)).digest('hex')

  // Contagem só sobre os canais do mapa; canais além do mapa ficam vazios e contam como falso positivo se detectados.
  const conta = contar(amplitudes, rx.map((x) => x.presente))
  const linhas = canais.map((c) => {
    const r = rx[c.i]
    const l = c.l
    const reconstruida = c.amplitude != null && r.presente ? desnormalizar(r.amplitude, 'velocidade') : null
    // Erro do protocolo: contra o valor representável (já limitado à faixa).
    // Erro total: contra o valor observado; difere só quando há saturação.
    const representavel = l && c.amplitude != null ? Math.min(faixa.max, Math.max(faixa.min, l.velocidade)) : null
    return {
      canal: CANAIS[c.i].id, razao: CANAIS[c.i].ratio, idVeiculo: c.id, estado: c.estado,
      velocidadeObservada: l ? l.velocidade : null,
      observedAt: l ? l.observedAt.toISOString() : null,
      datetimeServidor: l?.datetimeServidor ? l.datetimeServidor.toISOString() : null,
      fornecedor: l ? l.fornecedor : null,
      fornecedoresNoInstante: l ? l.fornecedoresNoInstante : null,
      divergenciaVelocidade: l ? l.divergenciaVelocidade : null,
      latenciaFonteS: l ? l.latenciaFonteS : null,
      idadeIngestaoS: l ? Math.round(l.idadeIngestaoS * 10) / 10 : null,
      amplitudeEnviada: c.amplitude, amplitudeRecebida: r.amplitude, presente: r.presente,
      velocidadeReconstruida: reconstruida,
      erroProtocolo: reconstruida != null && representavel != null ? Math.abs(reconstruida - representavel) : null,
      erroTotal: reconstruida != null && l ? Math.abs(reconstruida - l.velocidade) : null,
      saturado: c.saturado,
    }
  })
  const comErro = linhas.filter((x) => x.erroProtocolo != null)
  const leiturasMqtt = linhas.filter((x) => x.estado === 'observado').map((x) => ({
    chave: `smtr:${x.idVeiculo}:velocidade`, valor: x.velocidadeObservada!, unidade: UNIDADE_VELOCIDADE.unidade, instante: x.observedAt!,
  }))

  return {
    declaracao: DECLARACAO_MOBILIDADE,
    mapa: { versao: mapa.versao, status: mapa.status, servico: mapa.servico, veiculos: [...mapa.veiculos] },
    unidade: UNIDADE_VELOCIDADE,
    faixa: { parametro: 'velocidade', ...faixa, normalizacao: 'a = 0,1 + 0,9 × clamp(v/100, 0, 1)' },
    fonte: {
      ok: res.ok, erro: res.erro, minutoConsultado: res.minutoConsultado, coletadoEm: res.coletadoEm, duracaoMs: res.duracaoMs,
      paginas: res.paginas, provedores: res.provedores, registros: res.registros, veiculosNaLinha: res.veiculosNaLinha,
      rejeitadas: res.rejeitadas, divergencias: res.divergencias,
      ...LICENCA_SMTR, sourceUrl: SMTR_FICHA,
    },
    quadro: {
      perfil: PERFIL, ...QUADRO, resolucaoHz: DF, binsInteiros: BINS.every((k) => Number.isInteger(k)), pcmBits: 16,
      semente: String(semente), snrSolicitadoDb: SNR_OPERACIONAL_DB, snrMedidoDb: tx.snrMedidoDb,
      picoDbfs: tx.picoDbfs, fatorCristaDb: tx.fatorCristaDb, clippingTx: tx.clippingTx, clippingRx: tx.clippingRx,
      hashPcmSha256: hashPcm, tempoMs,
    },
    canais: linhas,
    metricas: {
      canaisNoMapa: mapa.veiculos.length,
      observados: linhas.filter((x) => x.estado === 'observado').length,
      antigos: linhas.filter((x) => x.estado === 'antigo').length,
      ausentes: linhas.filter((x) => x.estado === 'ausente').length,
      saturados: linhas.filter((x) => x.saturado).length,
      ...conta, recall: taxa(conta.tp, conta.fn), precisao: taxa(conta.tp, conta.fp),
      maeAmplitude: comErro.length ? comErro.reduce((a, x) => a + Math.abs(x.amplitudeRecebida - x.amplitudeEnviada!), 0) / comErro.length : null,
      maeVelocidade: comErro.length ? comErro.reduce((a, x) => a + x.erroProtocolo!, 0) / comErro.length : null,
      maxErroVelocidade: comErro.length ? Math.max(...comErro.map((x) => x.erroProtocolo!)) : null,
      decodificadorCego: { canaisAchados: cego.achados.filter(Boolean).length, picosTotais: cego.picosTotais, falsos: cego.falsos },
    },
    mqttBaseline: baselineMqtt(leiturasMqtt, 'nautam/live/mobilidade'),
  }
}

// Registro de execução quando a fonte falha: sem quadro, com o motivo.
export function quadroIndisponivel(res: ResultadoSmtr, mapa: Mapa = MAPA_MOBILIDADE) {
  return {
    declaracao: DECLARACAO_MOBILIDADE,
    mapa: { versao: mapa.versao, status: mapa.status, servico: mapa.servico, veiculos: [...mapa.veiculos] },
    unidade: UNIDADE_VELOCIDADE,
    fonte: { ok: false, erro: res.erro, minutoConsultado: res.minutoConsultado, coletadoEm: res.coletadoEm, duracaoMs: res.duracaoMs, ...LICENCA_SMTR, sourceUrl: SMTR_FICHA },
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
