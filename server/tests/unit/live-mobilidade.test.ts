// NAUTAM-DT-02 — quadro lógico experimental de mobilidade.
// Vetores SINTÉTICOS determinísticos (permitidos só em testes unitários e de
// regressão): leituras montadas à mão para exercitar cada regra do quadro.
import { describe, expect, it } from 'vitest'
import { computeHn, channelTable } from '../../src/protocol/h16'
import { QUADRO, BINS, ESCALA_PCM, executarProtocolo, CHAVES_SERIES } from '../../src/live/protocolo'
import { executarQuadroMobilidade, observacoesMobilidade, aplicarRetencaoMobilidade, quadroIndisponivel } from '../../src/live/mobilidade'
import { MAPA_MOBILIDADE, RETENCAO_MOBILIDADE_DIAS, SMTR_IDADE_MAXIMA_S } from '../../src/live/config'
import type { LeituraSmtr, ResultadoSmtr } from '../../src/live/smtr'
import type { Observacao } from '../../src/live/tipos'

const SLOT = '2026-12-13T15:05:00.000Z'
const COLETA = new Date('2026-12-13T15:05:40Z')
const MAPA = { versao: 'teste-v0', status: 'sintético', servico: '483', veiculos: ['V01', 'V02', 'V03', 'V04', 'V05', 'V06', 'V07', 'V08', 'V09', 'V10', 'V11', 'V12'] }

function leitura(id: string, velocidade: number, idadeS = 90): LeituraSmtr {
  const observedAt = new Date(COLETA.getTime() - idadeS * 1000)
  return { idVeiculo: id, fornecedor: 'f1', velocidade, observedAt, datetimeServidor: new Date(observedAt.getTime() + 5000),
    latenciaFonteS: 5, idadeIngestaoS: idadeS, antiga: idadeS > SMTR_IDADE_MAXIMA_S, fornecedoresNoInstante: 1, registrosNoInstante: 1, divergenciaVelocidade: null }
}
function resultado(leituras: LeituraSmtr[]): ResultadoSmtr {
  return { fonte: 'smtr', ok: true, erro: null, servico: '483', minutoConsultado: '2026-12-13T15:03:00.000Z', coletadoEm: COLETA.toISOString(),
    paginas: 1, duracaoMs: 120, provedores: { f1: 'ok' }, registros: leituras.length, veiculosNaLinha: leituras.length, rejeitadas: {}, divergencias: 0, leituras }
}
const doze = () => MAPA.veiculos.map((id, i) => leitura(id, i * 7))

describe('invariantes do núcleo (preservados)', () => {
  it('H16 = 159 razões; Omnigrid = H16 × {+1, −1} = 318 endereços distintos', () => {
    const hn = computeHn(16)
    expect(hn).toHaveLength(159)
    const omnigrid = hn.flatMap((r) => [1, -1].map((p) => `O(${r.a}/${r.b}, ${p > 0 ? '+' : '-'})`))
    expect(omnigrid).toHaveLength(318)
    expect(new Set(omnigrid).size).toBe(318)
  })

  it('HPM-D48: 12 canais, f0 6 kHz, 48 kHz, 480 amostras, PCM de 16 bits, bins inteiros', () => {
    expect(channelTable(QUADRO.f0)).toHaveLength(12)
    expect(QUADRO).toMatchObject({ f0: 6000, sampleRate: 48000, n: 480 })
    expect(BINS.every(Number.isInteger)).toBe(true)
    const q = executarQuadroMobilidade(resultado(doze()), SLOT, MAPA).quadro
    expect(q).toMatchObject({ perfil: 'HPM-D48', f0: 6000, sampleRate: 48000, n: 480, pcmBits: 16, binsInteiros: true })
  })

  it('mapa versionado tem no máximo 12 veículos, sem repetição, e é marcado como experimental', () => {
    expect(MAPA_MOBILIDADE.veiculos.length).toBeLessThanOrEqual(12)
    expect(new Set(MAPA_MOBILIDADE.veiculos).size).toBe(MAPA_MOBILIDADE.veiculos.length)
    expect(MAPA_MOBILIDADE.status).toContain('não homologado')
    expect(() => executarQuadroMobilidade(resultado([]), SLOT, { ...MAPA, veiculos: [...MAPA.veiculos, 'V13'] })).toThrow()
  })
})

describe('normalização, ausência e saturação', () => {
  it('a = 0,1 + 0,9 × clamp(v/100): parado vira piso 0,10, 50 km/h vira 0,55, 100 km/h vira 1', () => {
    const q = executarQuadroMobilidade(resultado([leitura('V01', 0), leitura('V02', 50), leitura('V03', 100)]), SLOT, MAPA)
    expect(q.canais.slice(0, 3).map((c) => c.amplitudeEnviada)).toEqual([0.1, 0.55, 1])
  })

  it('veículo parado é detectado; veículo ausente não gera tom e não vira zero', () => {
    const q = executarQuadroMobilidade(resultado([leitura('V01', 0)]), SLOT, MAPA)
    expect(q.canais[0]).toMatchObject({ estado: 'observado', presente: true, velocidadeObservada: 0 })
    expect(q.canais[1]).toMatchObject({ estado: 'ausente', amplitudeEnviada: null, presente: false, velocidadeObservada: null, velocidadeReconstruida: null })
  })

  it('ausência não desloca os canais: V05 fica no canal 5 com ou sem V01..V04', () => {
    const todos = executarQuadroMobilidade(resultado(doze()), SLOT, MAPA)
    const so5 = executarQuadroMobilidade(resultado([leitura('V05', 28)]), SLOT, MAPA)
    expect(so5.canais[4]).toMatchObject({ idVeiculo: 'V05', canal: todos.canais[4].canal, razao: todos.canais[4].razao, estado: 'observado' })
    expect(so5.canais.filter((c) => c.estado === 'observado')).toHaveLength(1)
  })

  it('veículo fora do mapa é ignorado; a ordem dos canais não depende da ordem de chegada', () => {
    const a = executarQuadroMobilidade(resultado([leitura('X99', 40), ...doze()]), SLOT, MAPA)
    const b = executarQuadroMobilidade(resultado([...doze()].reverse()), SLOT, MAPA)
    expect(a.canais.map((c) => c.idVeiculo)).toEqual(MAPA.veiculos)
    expect(a.quadro!.hashPcmSha256).toBe(b.quadro!.hashPcmSha256)
  })

  it('observação antiga não entra no quadro e fica marcada como antiga', () => {
    const q = executarQuadroMobilidade(resultado([leitura('V01', 30, SMTR_IDADE_MAXIMA_S + 1)]), SLOT, MAPA)
    expect(q.canais[0]).toMatchObject({ estado: 'antigo', amplitudeEnviada: null, velocidadeObservada: 30 })
    expect(q.metricas.antigos).toBe(1)
  })

  it('acima de 100 km/h: satura, marca e separa erro do protocolo de erro total', () => {
    const q = executarQuadroMobilidade(resultado([leitura('V01', 130)]), SLOT, MAPA)
    const c = q.canais[0]
    expect(c.saturado).toBe(true)
    expect(c.amplitudeEnviada).toBe(1)
    expect(c.velocidadeReconstruida!).toBeLessThanOrEqual(100)
    expect(c.erroProtocolo!).toBeLessThan(3)      // contra o valor representável (100)
    expect(c.erroTotal!).toBeGreaterThan(27)      // contra o observado (130)
    expect(q.metricas.saturados).toBe(1)
  })

  it('PCM sem clipping com os 12 canais no máximo', () => {
    const q = executarQuadroMobilidade(resultado(MAPA.veiculos.map((id) => leitura(id, 100))), SLOT, MAPA)
    expect(q.quadro!.clippingTx).toBe(0)
    expect(q.quadro!.picoDbfs!).toBeLessThanOrEqual(-1 + 1e-9)
  })
})

describe('reprodutibilidade e integridade', () => {
  it('mesmo slot e mesmas leituras: PCM idêntico byte a byte (SHA-256); slot diferente: ruído diferente', () => {
    const a = executarQuadroMobilidade(resultado(doze()), SLOT, MAPA)
    const b = executarQuadroMobilidade(resultado(doze()), SLOT, MAPA)
    const c = executarQuadroMobilidade(resultado(doze()), '2026-12-13T15:10:00.000Z', MAPA)
    expect(a.quadro!.hashPcmSha256).toMatch(/^[0-9a-f]{64}$/)
    expect(b.quadro!.hashPcmSha256).toBe(a.quadro!.hashPcmSha256)
    expect(b.canais.map((x) => x.amplitudeRecebida)).toEqual(a.canais.map((x) => x.amplitudeRecebida))
    expect(c.quadro!.semente).not.toBe(a.quadro!.semente)
    // O hash é do PCM transmitido (antes do ruído): mesmas amplitudes, mesmo PCM.
    expect(c.quadro!.hashPcmSha256).toBe(a.quadro!.hashPcmSha256)
  })

  it('valor diferente muda o hash do PCM', () => {
    const a = executarQuadroMobilidade(resultado(doze()), SLOT, MAPA)
    const l = doze(); l[3] = leitura('V04', 22)
    expect(executarQuadroMobilidade(resultado(l), SLOT, MAPA).quadro!.hashPcmSha256).not.toBe(a.quadro!.hashPcmSha256)
  })

  it('a semente do quadro de mobilidade é diferente da do quadro OpenAQ/ONS no mesmo slot', () => {
    const p = executarProtocolo([], SLOT)
    expect(executarQuadroMobilidade(resultado(doze()), SLOT, MAPA).quadro!.semente).not.toBe(p.noiseSeed)
  })
})

describe('minimização e persistência', () => {
  it('só veículos do mapa e com observação atual viram observação persistida; sem coordenadas; atribuição SMTR/PCRJ', () => {
    const obs = observacoesMobilidade(resultado([leitura('V01', 12), leitura('X99', 30), leitura('V02', 9, SMTR_IDADE_MAXIMA_S + 30)]), MAPA)
    expect(obs.map((o) => o.stationRef)).toEqual(['V01'])
    expect(obs[0]).toMatchObject({ provider: 'smtr', sensorRef: 'smtr:V01:velocidade', parameter: 'velocidade', unit: 'km/h', licenseName: 'CC BY 4.0' })
    expect(obs[0].attribution).toBe('Secretaria Municipal de Transportes — SMTR, Prefeitura da Cidade do Rio de Janeiro — PCRJ')
    const q = executarQuadroMobilidade(resultado(doze()), SLOT, MAPA)
    expect(JSON.stringify([obs, q])).not.toMatch(/latitude|longitude|"lat"|"lon"/)
    expect(q.unidade.status).toContain('inferida')
  })

  it('fonte indisponível: registro sem quadro e com o motivo', () => {
    const r = { ...resultado([]), ok: false, erro: 'SMTR: HTTP 503' }
    expect(quadroIndisponivel(r)).toMatchObject({ quadro: null, canais: [], fonte: { ok: false, erro: 'SMTR: HTTP 503' } })
  })

  it('retenção de 30 dias: apaga só observações SMTR e anula só mobilityFrame antigos', async () => {
    const agora = new Date('2026-12-13T15:00:00Z')
    const dia = 86_400_000
    const obs: Pick<Observacao, 'provider' | 'observedAt'>[] = [
      { provider: 'smtr', observedAt: new Date(agora.getTime() - 31 * dia) },
      { provider: 'smtr', observedAt: new Date(agora.getTime() - 29 * dia) },
      { provider: 'openaq', observedAt: new Date(agora.getTime() - 400 * dia) },
      { provider: 'ons', observedAt: new Date(agora.getTime() - 400 * dia) },
    ]
    const runs = [
      { slotUtc: new Date(agora.getTime() - 31 * dia), mobilityFrame: { x: 1 } as unknown, metrics: { m: 1 } },
      { slotUtc: new Date(agora.getTime() - 29 * dia), mobilityFrame: { x: 2 } as unknown, metrics: { m: 2 } },
    ]
    const db = {
      liveObservation: { async deleteMany({ where }: any) {
        const antes = obs.length
        for (let i = obs.length - 1; i >= 0; i--) if (obs[i].provider === where.provider && obs[i].observedAt < where.observedAt.lt) obs.splice(i, 1)
        return { count: antes - obs.length }
      } },
      liveRun: { async updateMany({ where, data }: any) {
        let n = 0
        for (const r of runs) if (r.slotUtc < where.slotUtc.lt && r.mobilityFrame != null) { r.mobilityFrame = null; n++; void data }
        return { count: n }
      } },
    }
    const r = await aplicarRetencaoMobilidade(db, agora)
    expect(RETENCAO_MOBILIDADE_DIAS).toBe(30)
    expect(r).toMatchObject({ observacoesApagadas: 1, quadrosAnulados: 1 })
    expect(obs.map((o) => o.provider)).toEqual(['smtr', 'openaq', 'ons'])
    expect(runs.map((x) => [x.mobilityFrame, x.metrics])).toEqual([[null, { m: 1 }], [{ x: 2 }, { m: 2 }]])
  })
})

describe('compatibilidade OpenAQ/ONS', () => {
  it('as 12 séries e o mapa do quadro principal não mudaram', () => {
    expect(CHAVES_SERIES).toEqual([
      'openaq:162:pm25', 'openaq:162:o3', 'openaq:212:pm10', 'openaq:212:no2', 'openaq:213:pm25', 'openaq:215:o3',
      'openaq:216:no2', 'openaq:217:pm25', 'ons:SIN:carga', 'ons:SIN:geracao_hidraulica', 'ons:SIN:geracao_eolica', 'ons:SIN:geracao_solar',
    ])
    expect(ESCALA_PCM).toBeCloseTo(10 ** (-1 / 20) / 12, 15)
  })
})
