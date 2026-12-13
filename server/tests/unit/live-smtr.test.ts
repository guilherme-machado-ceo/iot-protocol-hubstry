// NAUTAM-DT-02 — adaptador SMTR.
// Fixtures em tests/fixtures/smtr/: observações REAIS com precisão geográfica
// reduzida (lat/lon truncadas para 3 casas; ver README). Casos limítrofes usam
// vetores SINTÉTICOS determinísticos, marcados como tais.
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { coletarSMTR, minutoConsultado, processarRegistros } from '../../src/live/smtr'
import { BBOX_RIO, SMTR_IDADE_MAXIMA_S, SMTR_MAX_PAGINAS, UNIDADE_VELOCIDADE, MAPA_MOBILIDADE } from '../../src/live/config'
import type { Fetch } from '../../src/live/tipos'

const DIR = join(__dirname, '..', 'fixtures', 'smtr')
const FIXTURES = readdirSync(DIR).filter((n) => n.endsWith('.json')).sort()
const fixture = (n: string) => JSON.parse(readFileSync(join(DIR, n), 'utf8'))

// Sintético: registro mínimo válido, dentro do município.
const T = '2026-12-13T15:03:30Z'
function reg(o: Record<string, unknown> = {}) {
  return { id_veiculo: 'S0001', fornecedor: 'f1', sistema: 'sppo', servico: '483', latitude: -22.9, longitude: -43.3,
    velocidade: 20, datetime: T, datetime_servidor: '2026-12-13T15:03:35Z', ...o }
}
const COLETA = new Date('2026-12-13T15:05:00Z')

describe('fixtures reais da linha 483', () => {
  it('existem, declaram proveniência, licença, atribuição e a redução de precisão', () => {
    expect(FIXTURES.length).toBeGreaterThanOrEqual(2)
    for (const n of FIXTURES) {
      const p = fixture(n)._proveniencia
      expect(p.natureza).toBe('observações reais com precisão geográfica reduzida')
      expect(p.licenca).toContain('CC BY 4.0')
      expect(p.atribuicao).toBe('Secretaria Municipal de Transportes — SMTR, Prefeitura da Cidade do Rio de Janeiro — PCRJ')
      expect(p.transformacao).toContain('3 casas decimais')
      expect(p.verificacao.classificacaoMunicipioAlterada).toBe(0)
    }
  })

  it('nenhuma coordenada na fixture tem mais de 3 casas decimais', () => {
    for (const n of FIXTURES) for (const r of fixture(n).data) {
      for (const c of [r.latitude, r.longitude]) expect(Math.abs(c * 1000 - Math.round(c * 1000))).toBeLessThan(1e-6)
    }
  })

  it('processa a fixture: um registro por veículo, deduplicado, sem coordenadas na saída', () => {
    const d = fixture(FIXTURES[0])
    const coletado = new Date(d._proveniencia.coletadoEm)
    const r = processarRegistros(d.data, '483', coletado)
    const ids = r.leituras.map((l) => l.idVeiculo)
    expect(ids.length).toBeGreaterThan(0)
    expect(new Set(ids).size).toBe(ids.length)
    expect([...ids].sort()).toEqual(ids)
    expect(r.leituras.length).toBeLessThan(d.data.length) // a fonte manda vários registros por veículo
    expect(JSON.stringify(r)).not.toMatch(/latitude|longitude/)
    for (const l of r.leituras) {
      expect(l.velocidade).toBeGreaterThanOrEqual(0)
      expect(l.idadeIngestaoS).toBeGreaterThan(0)
      expect(l.antiga).toBe(l.idadeIngestaoS > SMTR_IDADE_MAXIMA_S)
    }
  })

  it('identidade estável: os veículos do mapa aparecem nas fixtures com o mesmo serviço', () => {
    const vistos = new Set(FIXTURES.flatMap((n) => fixture(n).data.filter((r: any) => r.servico === '483').map((r: any) => r.id_veiculo)))
    const presentes = MAPA_MOBILIDADE.veiculos.filter((v) => vistos.has(v))
    expect(presentes.length).toBeGreaterThan(0)
    for (const n of FIXTURES) for (const r of fixture(n).data) {
      if (MAPA_MOBILIDADE.veiculos.includes(r.id_veiculo)) expect(r.servico).toBe('483')
    }
  })

  it('coletarSMTR sobre a fixture real servida por fetch simulado: ok, 1 página, minuto e atribuição', async () => {
    const d = fixture(FIXTURES[0])
    const chamadas: string[] = []
    const f = (async (u: string) => { chamadas.push(u); return Response.json(d) }) as unknown as Fetch
    const agora = new Date(new Date(d.minuto_utc).getTime() + 2 * 60_000 + 10_000)
    const r = await coletarSMTR(f, agora)
    expect(r).toMatchObject({ ok: true, paginas: 1, erro: null, minutoConsultado: new Date(d.minuto_utc).toISOString() })
    expect(chamadas[0]).toContain('sistema=sppo')
    expect(chamadas[0]).toContain('servico=483')
    expect(chamadas[0]).toContain(`minuto_utc=${encodeURIComponent(d.minuto_utc)}`)
    expect(r.veiculosNaLinha).toBeGreaterThan(0)
  })
})

describe('regras do adaptador (vetores sintéticos)', () => {
  it('esquema estrito: tipo errado, id malformado e campo obrigatório ausente são rejeitados', () => {
    const r = processarRegistros([reg({ velocidade: '20' }), reg({ id_veiculo: 'A B' }), (({ datetime, ...x }) => x)(reg()), reg()], '483', COLETA)
    expect(r.rejeitadas.esquema).toBe(3)
    expect(r.leituras).toHaveLength(1)
  })

  it('deduplicação: vence o instante mais recente; empate entre fornecedores, o primeiro em ordem alfabética; divergência contada', () => {
    const r = processarRegistros([
      reg({ fornecedor: 'zirix', velocidade: 30, datetime: '2026-12-13T15:03:00Z' }),
      reg({ fornecedor: 'zirix', velocidade: 31 }),
      reg({ fornecedor: 'conecta', velocidade: 33 }),
    ], '483', COLETA)
    expect(r.leituras).toHaveLength(1)
    expect(r.leituras[0]).toMatchObject({ fornecedor: 'conecta', velocidade: 33, fornecedoresNoInstante: 2, divergenciaVelocidade: 2 })
    expect(r.divergencias).toBe(1)
    // Ordem de chegada não muda o resultado.
    const r2 = processarRegistros([reg({ fornecedor: 'conecta', velocidade: 33 }), reg({ fornecedor: 'zirix', velocidade: 31 })], '483', COLETA)
    expect(r2.leituras[0]).toMatchObject({ fornecedor: 'conecta', velocidade: 33 })
  })

  // R04: empate residual — mesmo veículo, mesmo fornecedor e mesmo instante, valores diferentes.
  it('empate residual: menor velocidade vence; depois datetime_servidor mais antigo; divergência registrada', () => {
    const r = processarRegistros([
      reg({ velocidade: 25, datetime_servidor: '2026-12-13T15:03:36Z' }),
      reg({ velocidade: 22, datetime_servidor: '2026-12-13T15:03:37Z' }),
      reg({ velocidade: 22, datetime_servidor: '2026-12-13T15:03:35Z' }),
    ], '483', COLETA)
    expect(r.leituras[0]).toMatchObject({ fornecedor: 'f1', velocidade: 22, fornecedoresNoInstante: 1, registrosNoInstante: 3, divergenciaVelocidade: 3 })
    expect(r.leituras[0].datetimeServidor!.toISOString()).toBe('2026-12-13T15:03:35.000Z')
    expect(r.divergencias).toBe(1)
    // Registros idênticos não contam como divergência.
    expect(processarRegistros([reg(), reg()], '483', COLETA)).toMatchObject({ divergencias: 0, leituras: [{ divergenciaVelocidade: 0, registrosNoInstante: 2 }] })
  })

  it('deduplicação invariante a permutação: as 120 ordens de 5 registros dão a mesma saída', () => {
    const regs = [
      reg({ fornecedor: 'zirix', velocidade: 10 }),
      reg({ fornecedor: 'conecta', velocidade: 30, datetime_servidor: null }),
      reg({ fornecedor: 'conecta', velocidade: 30, datetime_servidor: '2026-12-13T15:03:39Z' }),
      reg({ fornecedor: 'conecta', velocidade: 40 }),
      reg({ fornecedor: 'conecta', velocidade: 5, datetime: '2026-12-13T15:03:00Z' }), // instante anterior: descartado
    ]
    const perms = (xs: unknown[]): unknown[][] => (xs.length <= 1 ? [xs] : xs.flatMap((x, i) => perms([...xs.slice(0, i), ...xs.slice(i + 1)]).map((p) => [x, ...p])))
    const saidas = new Set(perms(regs).map((p) => JSON.stringify(processarRegistros(p, '483', COLETA))))
    expect(perms(regs)).toHaveLength(120)
    expect(saidas.size).toBe(1)
    const unica = JSON.parse([...saidas][0])
    expect(unica.leituras[0]).toMatchObject({ fornecedor: 'conecta', velocidade: 30, datetimeServidor: '2026-12-13T15:03:39.000Z', registrosNoInstante: 4, fornecedoresNoInstante: 2, divergenciaVelocidade: 30 })
  })

  it('outra linha, velocidade nula ou negativa, instante inválido e registro futuro são rejeitados com motivo', () => {
    const r = processarRegistros([
      reg({ servico: '484' }), reg({ velocidade: null }), reg({ velocidade: -1 }), reg({ datetime: 'xxxxxxxxxxxxxxxxxxxxxxxx' }),
      reg({ datetime: '2026-12-13T15:04:00Z', datetime_servidor: '2026-12-13T15:03:40Z' }), // 20 s à frente do servidor
      reg({ datetime: '2026-12-13T15:05:30Z', datetime_servidor: null }),                     // 30 s à frente da coleta
    ], '483', COLETA)
    expect(r.rejeitadas).toEqual({ outra_linha: 1, velocidade_invalida: 2, instante_invalido: 1, futuro: 2 })
    expect(r.leituras).toEqual([])
  })

  it('relógio do veículo até 10 s adiantado é aceito (medido: até 8 s)', () => {
    const r = processarRegistros([reg({ datetime: '2026-12-13T15:03:44Z', datetime_servidor: '2026-12-13T15:03:35Z' })], '483', COLETA)
    expect(r.leituras).toHaveLength(1)
    expect(r.leituras[0].latenciaFonteS).toBe(-9)
  })

  it('limites do município, testados exatamente na borda (vetores sintéticos, precisão total)', () => {
    const dentro = [[BBOX_RIO.latMin, BBOX_RIO.lonMin], [BBOX_RIO.latMax, BBOX_RIO.lonMax]]
    const fora = [[BBOX_RIO.latMin - 0.0001, -43.3], [BBOX_RIO.latMax + 0.0001, -43.3], [-22.9, BBOX_RIO.lonMin - 0.0001], [-22.9, BBOX_RIO.lonMax + 0.0001], [0, 0]]
    const r = processarRegistros([...dentro, ...fora].map(([la, lo], i) => reg({ id_veiculo: `B${i}`, latitude: la, longitude: lo })), '483', COLETA)
    expect(r.leituras.map((l) => l.idVeiculo)).toEqual(['B0', 'B1'])
    expect(r.rejeitadas.fora_do_municipio).toBe(fora.length)
  })

  it('três idades: latência da fonte, idade na ingestão (coleta real) e limiar de obsolescência', () => {
    const r = processarRegistros([
      reg({ id_veiculo: 'A', datetime: '2026-12-13T15:03:30Z', datetime_servidor: '2026-12-13T15:03:40Z' }),
      reg({ id_veiculo: 'B', datetime: '2026-12-13T15:00:59Z', datetime_servidor: '2026-12-13T15:03:01Z' }), // represado: 241 s
    ], '483', COLETA)
    expect(r.leituras.map((l) => [l.idVeiculo, l.latenciaFonteS, l.idadeIngestaoS, l.antiga])).toEqual([['A', 10, 90, false], ['B', 122, 241, true]])
  })

  it('minuto consultado: o minuto UTC fechado há pelo menos 60 s', () => {
    expect(minutoConsultado(new Date('2026-12-13T15:05:00Z')).toISOString()).toBe('2026-12-13T15:03:00.000Z')
    expect(minutoConsultado(new Date('2026-12-13T15:05:59.9Z')).toISOString()).toBe('2026-12-13T15:03:00.000Z')
  })

  it('unidade de velocidade declarada como inferida, não documentada', () => {
    expect(UNIDADE_VELOCIDADE).toEqual({ unidade: 'km/h', status: 'inferida empiricamente; a fonte não documenta a unidade' })
  })
})

describe('isolamento de falhas (nunca lança exceção)', () => {
  const env = (data: unknown[], next_cursor: string | null = null) => ({ minuto_utc: '2026-12-13T15:03:00Z', next_cursor, providers_status: { f1: 'ok' }, data })

  it('HTTP 503, rede fora, JSON inválido e envelope fora do esquema viram { ok: false, erro }', async () => {
    const casos: [Fetch, string][] = [
      [(async () => new Response('x', { status: 503 })) as unknown as Fetch, 'SMTR: HTTP 503'],
      [(async () => { throw new TypeError('fetch failed') }) as unknown as Fetch, 'fetch failed'],
      [(async () => new Response('{ não é json', { status: 200 })) as unknown as Fetch, ''],
      [(async () => Response.json({ data: 'x' })) as unknown as Fetch, 'SMTR: envelope fora do esquema'],
    ]
    for (const [f, msg] of casos) {
      const r = await coletarSMTR(f, COLETA)
      expect(r.ok).toBe(false)
      expect(r.leituras).toEqual([])
      expect(r.erro).toBeTruthy()
      if (msg) expect(r.erro).toContain(msg)
    }
  })

  it('timeout: o sinal de abortar chega ao fetch e a coleta termina como falha', async () => {
    let sinal: AbortSignal | undefined
    const f = (async (_u: string, init: RequestInit) => {
      sinal = init.signal ?? undefined
      return new Promise((_, rej) => init.signal!.addEventListener('abort', () => rej(new DOMException('timeout', 'TimeoutError'))))
    }) as unknown as Fetch
    const r = await coletarSMTR(f, COLETA)
    expect(sinal).toBeDefined()
    expect(r.ok).toBe(false)
    expect(r.duracaoMs).toBeLessThan(5_000 + 1_000)
  }, 10_000)

  it('paginação: segue next_cursor e para no limite de páginas', async () => {
    let n = 0
    const f = (async (u: string) => { n++; return Response.json(env([reg({ id_veiculo: `P${n}` })], u.includes('cursor=c2') ? null : `c${n + 1}`)) }) as unknown as Fetch
    const r = await coletarSMTR(f, COLETA)
    expect(r).toMatchObject({ ok: true, paginas: 2, veiculosNaLinha: 2 })
    const sempre = (async () => Response.json(env([reg()], 'mais'))) as unknown as Fetch
    const r2 = await coletarSMTR(sempre, COLETA)
    expect(r2).toMatchObject({ ok: false, paginas: SMTR_MAX_PAGINAS })
  })

  it('o erro não carrega o corpo da resposta (que traria coordenadas)', async () => {
    const f = (async () => new Response(JSON.stringify({ latitude: -22.9 }), { status: 500 })) as unknown as Fetch
    const r = await coletarSMTR(f, COLETA)
    expect(r.erro).toBe('SMTR: HTTP 500')
  })
})
