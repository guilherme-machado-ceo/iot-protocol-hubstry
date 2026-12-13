// NAUTAM-DT-02 — validação experimental do quadro de mobilidade (M01/M08).
//
// Duas partes, com naturezas diferentes:
//  1. Dados físicos reais (velocidades das fixtures da linha 483, mapa mob-483-v0)
//     passando pelo processamento digital e pelo CANAL EMULADO (AWGN a 20 dB),
//     com várias realizações de ruído (uma por slot). Mede recall, precisão, MAE
//     de amplitude, MAE e p99 do erro em km/h, clipping e latência.
//  2. Verificação da derivação analítica com vetor SINTÉTICO (12 tons de
//     amplitude 0,55), só para conferir a fórmula do erro.
// O erro medido aqui é do protocolo (reconstrução). A incerteza da própria fonte
// (unidade inferida; ~6 km/h contra a velocidade derivada das posições) é outra coisa.
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { processarRegistros, type ResultadoSmtr } from '../../src/live/smtr'
import { executarQuadroMobilidade } from '../../src/live/mobilidade'
import { MAPA_MOBILIDADE } from '../../src/live/config'
import { ESCALA_PCM, QUADRO, receptorHpm, transmitir, SNR_OPERACIONAL_DB } from '../../src/live/protocolo'

const DIR = join(__dirname, '..', 'fixtures', 'smtr')
const FIXTURES = readdirSync(DIR).filter((n) => n.endsWith('.json')).sort()
const REALIZACOES = 200
const pct = (xs: number[], p: number) => { const s = [...xs].sort((a, b) => a - b); return s[Math.min(s.length - 1, Math.floor(p * s.length))] }

function resultadoDe(n: string): ResultadoSmtr {
  const d = JSON.parse(readFileSync(join(DIR, n), 'utf8'))
  // Idade avaliada no instante em que a fixture foi coletada (dado real, sem rejuvenescer).
  const coletadoEm = new Date(d._proveniencia.coletadoEm)
  const p = processarRegistros(d.data, '483', coletadoEm)
  return { fonte: 'smtr', ok: true, erro: null, servico: '483', minutoConsultado: d.minuto_utc, coletadoEm: coletadoEm.toISOString(), paginas: 1,
    duracaoMs: 0, provedores: d.providers_status ?? {}, registros: d.data.length, veiculosNaLinha: p.leituras.length,
    rejeitadas: p.rejeitadas, divergencias: p.divergencias, leituras: p.leituras }
}

describe('experimento: velocidades reais da linha 483, canal emulado a 20 dB', () => {
  it(`${REALIZACOES} realizações de ruído por fixture: metas experimentais iniciais`, () => {
    let tp = 0, fp = 0, fn = 0, clipping = 0, quadros = 0
    const errAmp: number[] = [], errKmh: number[] = [], tempos: number[] = [], ocupacao: number[] = []
    const hashes = new Set<string>()
    for (const n of FIXTURES) {
      const res = resultadoDe(n)
      for (let k = 0; k < REALIZACOES; k++) {
        const slot = new Date(Date.UTC(2026, 11, 13, 0, 0) + k * 300_000).toISOString()
        const q = executarQuadroMobilidade(res, slot)
        const m = q.metricas
        tp += m.tp; fp += m.fp; fn += m.fn; quadros++
        clipping += q.quadro!.clippingTx
        tempos.push(q.quadro!.tempoMs)
        ocupacao.push(m.observados)
        hashes.add(q.quadro!.hashPcmSha256)
        for (const c of q.canais) if (c.erroProtocolo != null) { errKmh.push(c.erroProtocolo); errAmp.push(Math.abs(c.amplitudeRecebida - c.amplitudeEnviada!)) }
      }
    }
    const mean = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length
    const ev = {
      natureza: 'dados físicos reais (fixtures SMTR) + processamento digital + canal emulado AWGN',
      mapa: MAPA_MOBILIDADE.versao, fixtures: FIXTURES.length, quadros, snrDb: SNR_OPERACIONAL_DB,
      canaisObservadosPorQuadro: { min: Math.min(...ocupacao), max: Math.max(...ocupacao), de: MAPA_MOBILIDADE.veiculos.length },
      recall: tp / (tp + fn), precisao: tp / (tp + fp), tp, fp, fn,
      maeAmplitude: mean(errAmp), maeKmh: mean(errKmh), p99Kmh: pct(errKmh, 0.99), maxKmh: Math.max(...errKmh), amostrasErro: errKmh.length,
      clippingTx: clipping, latenciaMs: { p50: pct(tempos, 0.5), p95: pct(tempos, 0.95), max: Math.max(...tempos) },
      hashesPcmDistintos: hashes.size,
    }
    console.log('EVIDENCIA_DT02_EXPERIMENTO ' + JSON.stringify(ev))
    expect(errKmh.length).toBeGreaterThan(100)
    expect(ev.recall).toBeGreaterThanOrEqual(0.99)
    expect(ev.precisao).toBeGreaterThanOrEqual(0.99)
    expect(ev.maeAmplitude).toBeLessThanOrEqual(0.01)
    expect(ev.maeKmh).toBeLessThanOrEqual(1)
    expect(ev.p99Kmh).toBeLessThanOrEqual(3)
    expect(ev.clippingTx).toBe(0)
    expect(ev.latenciaMs.p95).toBeLessThanOrEqual(20)
    // O PCM transmitido depende só das leituras: um hash por fixture.
    expect(ev.hashesPcmDistintos).toBe(FIXTURES.length)
  }, 120_000)
})

describe('derivação analítica do erro (vetor sintético: 12 tons de amplitude 0,55)', () => {
  it('σ da amplitude recuperada ≈ √(P/SNR)·√(2/N) ≈ 0,0087; MAE ≈ 0,77 km/h', () => {
    // Escala 1 (amplitude original): P = 12·0,55²/2 = 1,815; σ_ruído = √(P/100) = 0,1347.
    // Escala 2 (PCM normalizada por ESCALA_PCM ≈ 0,07427): σ = 0,1347·0,07427 ≈ 0,0100.
    // Escala 3 (amplitude recuperada, ganho inverso 2/(N·ESCALA_PCM)): σ_a = σ_PCM·√(2/N)/ESCALA_PCM ≈ 0,0087.
    const P = (12 * 0.55 ** 2) / 2
    const sigmaOrig = Math.sqrt(P / 10 ** (SNR_OPERACIONAL_DB / 10))
    const sigmaPcm = sigmaOrig * ESCALA_PCM
    const sigmaA = (sigmaPcm * Math.sqrt(2 / QUADRO.n)) / ESCALA_PCM
    const maeKmhTeorico = (100 / 0.9) * sigmaA * Math.sqrt(2 / Math.PI)
    expect(P).toBeCloseTo(1.815, 3)
    expect(sigmaOrig).toBeCloseTo(0.1347, 4)
    expect(ESCALA_PCM).toBeCloseTo(0.07427, 5)
    expect(sigmaPcm).toBeCloseTo(0.0100, 4)
    expect(sigmaA).toBeCloseTo(0.0087, 4)
    expect(maeKmhTeorico).toBeCloseTo(0.77, 2)

    // Medição: 2.000 quadros com sementes fixas; erro com sinal na componente em fase.
    const amps = Array(12).fill(0.55)
    const erros: number[] = []
    for (let s = 1; s <= 2000; s++) receptorHpm(transmitir(amps, SNR_OPERACIONAL_DB, s).y).forEach((r) => erros.push(r.amplitude - 0.55))
    const media = erros.reduce((a, b) => a + b, 0) / erros.length
    const sd = Math.sqrt(erros.reduce((a, b) => a + (b - media) ** 2, 0) / (erros.length - 1))
    const maeKmh = (100 / 0.9) * erros.reduce((a, b) => a + Math.abs(b), 0) / erros.length
    console.log('EVIDENCIA_DT02_ANALITICO ' + JSON.stringify({ natureza: 'vetor sintético determinístico', P, sigmaOrig, sigmaPcm, sigmaA, maeKmhTeorico, sigmaMedido: sd, viesMedido: media, maeKmhMedido: maeKmh, amostras: erros.length }))
    expect(Math.abs(sd / sigmaA - 1)).toBeLessThan(0.1)
    expect(Math.abs(maeKmh / maeKmhTeorico - 1)).toBeLessThan(0.1)
  }, 120_000)
})
