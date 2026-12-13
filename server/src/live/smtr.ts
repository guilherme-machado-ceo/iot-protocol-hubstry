// Adaptador SMTR (NAUTAM-DT-02): GPS dos ônibus do Rio pela API Centralizada da
// Secretaria Municipal de Transportes (beta, CC BY 4.0, sem chave).
//
// Regras (documentadas em docs/pt/nautam-live-mobilidade.md):
//  - Consulta um único minuto UTC fechado, filtrado por sistema e serviço (linha).
//  - Validação estrita por registro (Zod): tipos obrigatórios; campos extras são
//    descartados sem leitura. Envelope inválido derruba só a coleta SMTR.
//  - Coordenadas: lidas só para conferir se a posição está no município e
//    descartadas em seguida. Nunca saem desta função.
//  - Deduplicação determinística por id_veiculo: vence o registro com o instante
//    do veículo mais recente; em empate, o fornecedor em ordem alfabética.
//    Divergência de velocidade entre fornecedores no mesmo instante é contada.
//  - Nunca lança exceção: falha vira { ok: false, erro } (isolamento de falhas).
import { z } from 'zod'
import {
  BBOX_RIO, MAPA_MOBILIDADE, SMTR_BASE, SMTR_DEFASAGEM_MIN, SMTR_FUTURO_TOLERANCIA_S,
  SMTR_IDADE_MAXIMA_S, SMTR_MAX_PAGINAS, SMTR_TIMEOUT_MS,
} from './config'
import type { Fetch } from './tipos'

const Envelope = z.object({
  minuto_utc: z.string(),
  next_cursor: z.string().nullable().optional(),
  providers_status: z.record(z.string(), z.string()).nullable().optional(),
  data: z.array(z.unknown()).max(5000),
})

const Registro = z.object({
  id_veiculo: z.string().regex(/^[A-Za-z0-9_-]{1,32}$/),
  fornecedor: z.string().min(1).max(64),
  servico: z.string().max(32).nullable(),
  latitude: z.number(),
  longitude: z.number(),
  velocidade: z.number().nullable(),
  datetime: z.string().min(20).max(40),
  datetime_servidor: z.string().min(20).max(40).nullable(),
})

export type MotivoRejeicao = 'esquema' | 'outra_linha' | 'instante_invalido' | 'futuro' | 'fora_do_municipio' | 'velocidade_invalida'

export interface LeituraSmtr {
  idVeiculo: string
  fornecedor: string
  velocidade: number          // unidade inferida (km/h), ver UNIDADE_VELOCIDADE
  observedAt: Date            // instante do AVL do veículo (UTC)
  datetimeServidor: Date | null
  latenciaFonteS: number | null // datetime_servidor − datetime
  idadeIngestaoS: number      // coletadoEm − datetime
  antiga: boolean             // idadeIngestaoS > SMTR_IDADE_MAXIMA_S
  fornecedoresNoInstante: number
  divergenciaVelocidade: number | null // |Δv| máximo entre fornecedores no mesmo instante
}

export interface ResultadoSmtr {
  fonte: 'smtr'
  ok: boolean
  erro: string | null
  servico: string
  minutoConsultado: string
  coletadoEm: string
  paginas: number
  duracaoMs: number
  provedores: Record<string, string>
  registros: number
  veiculosNaLinha: number
  rejeitadas: Partial<Record<MotivoRejeicao, number>>
  divergencias: number
  leituras: LeituraSmtr[]   // uma por veículo da linha, já deduplicada
}

export function minutoConsultado(agora: Date): Date {
  const m = Math.floor(agora.getTime() / 60_000) * 60_000
  return new Date(m - SMTR_DEFASAGEM_MIN * 60_000)
}

const instante = (s: string | null) => {
  if (s == null) return null
  const d = new Date(s)
  return Number.isNaN(d.getTime()) ? undefined : d
}

// Processamento puro (testável com fixtures reais): valida, filtra e deduplica.
export function processarRegistros(brutos: unknown[], servico: string, coletadoEm: Date) {
  const rejeitadas: Partial<Record<MotivoRejeicao, number>> = {}
  const rejeitar = (m: MotivoRejeicao) => { rejeitadas[m] = (rejeitadas[m] ?? 0) + 1 }
  const porVeiculo = new Map<string, { r: z.infer<typeof Registro>; dt: Date; srv: Date | null; v: number }[]>()

  for (const bruto of brutos) {
    const p = Registro.safeParse(bruto)
    if (!p.success) { rejeitar('esquema'); continue }
    const r = p.data
    if (r.servico !== servico) { rejeitar('outra_linha'); continue }
    const dt = instante(r.datetime), srv = instante(r.datetime_servidor)
    if (!dt || srv === undefined) { rejeitar('instante_invalido'); continue }
    const tol = SMTR_FUTURO_TOLERANCIA_S * 1000
    if ((srv && dt.getTime() > srv.getTime() + tol) || dt.getTime() > coletadoEm.getTime() + tol) { rejeitar('futuro'); continue }
    const { latitude: lat, longitude: lon } = r
    if (!(lat >= BBOX_RIO.latMin && lat <= BBOX_RIO.latMax && lon >= BBOX_RIO.lonMin && lon <= BBOX_RIO.lonMax)) { rejeitar('fora_do_municipio'); continue }
    if (r.velocidade == null || !Number.isFinite(r.velocidade) || r.velocidade < 0) { rejeitar('velocidade_invalida'); continue }
    const lista = porVeiculo.get(r.id_veiculo) ?? []
    lista.push({ r, dt, srv, v: r.velocidade })
    porVeiculo.set(r.id_veiculo, lista)
  }

  let divergencias = 0
  const leituras: LeituraSmtr[] = []
  for (const [id, lista] of [...porVeiculo.entries()].sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))) {
    const t = Math.max(...lista.map((x) => x.dt.getTime()))
    const noInstante = lista.filter((x) => x.dt.getTime() === t).sort((a, b) => (a.r.fornecedor < b.r.fornecedor ? -1 : a.r.fornecedor > b.r.fornecedor ? 1 : 0))
    const escolhido = noInstante[0]
    const vs = noInstante.map((x) => x.v)
    const forn = new Set(noInstante.map((x) => x.r.fornecedor)).size
    const div = forn > 1 ? Math.max(...vs) - Math.min(...vs) : null
    if (div != null && div > 0) divergencias++
    const idade = (coletadoEm.getTime() - t) / 1000
    leituras.push({
      idVeiculo: id, fornecedor: escolhido.r.fornecedor, velocidade: escolhido.v, observedAt: escolhido.dt,
      datetimeServidor: escolhido.srv, latenciaFonteS: escolhido.srv ? (escolhido.srv.getTime() - t) / 1000 : null,
      idadeIngestaoS: idade, antiga: idade > SMTR_IDADE_MAXIMA_S, fornecedoresNoInstante: forn, divergenciaVelocidade: div,
    })
  }
  return { leituras, rejeitadas, divergencias }
}

export async function coletarSMTR(f: Fetch = fetch, agora = new Date(), servico = MAPA_MOBILIDADE.servico): Promise<ResultadoSmtr> {
  const minuto = minutoConsultado(agora)
  const t0 = Date.now()
  const out: ResultadoSmtr = {
    fonte: 'smtr', ok: false, erro: null, servico, minutoConsultado: minuto.toISOString(), coletadoEm: agora.toISOString(),
    paginas: 0, duracaoMs: 0, provedores: {}, registros: 0, veiculosNaLinha: 0, rejeitadas: {}, divergencias: 0, leituras: [],
  }
  try {
    const sinal = AbortSignal.timeout(SMTR_TIMEOUT_MS)
    const brutos: unknown[] = []
    let cursor: string | null | undefined
    do {
      const q = new URLSearchParams({ sistema: MAPA_MOBILIDADE.sistema, servico, minuto_utc: minuto.toISOString().replace('.000Z', 'Z'), limit: '5000' })
      if (cursor) q.set('cursor', cursor)
      const r = await f(`${SMTR_BASE}?${q}`, { headers: { Accept: 'application/json', 'User-Agent': 'nautam-live/1.0 (Hubstry)' }, signal: sinal, redirect: 'error' })
      if (!r.ok) throw new Error(`SMTR: HTTP ${r.status}`)
      const env = Envelope.parse(await r.json())
      out.paginas++
      brutos.push(...env.data)
      out.provedores = env.providers_status ?? out.provedores
      cursor = env.next_cursor
    } while (cursor && out.paginas < SMTR_MAX_PAGINAS)
    if (cursor) throw new Error(`SMTR: mais de ${SMTR_MAX_PAGINAS} páginas`)
    // A idade na ingestão usa o instante real da coleta, não o minuto consultado.
    const coletadoEm = new Date(agora.getTime() + (Date.now() - t0))
    out.coletadoEm = coletadoEm.toISOString()
    const p = processarRegistros(brutos, servico, coletadoEm)
    Object.assign(out, { ok: true, registros: brutos.length, veiculosNaLinha: p.leituras.length, rejeitadas: p.rejeitadas, divergencias: p.divergencias, leituras: p.leituras })
  } catch (err) {
    // Mensagem curta, sem corpo da resposta (que traria coordenadas).
    out.erro = err instanceof z.ZodError ? 'SMTR: envelope fora do esquema' : (err instanceof Error ? err.message : String(err)).slice(0, 200)
  }
  out.duracaoMs = Date.now() - t0
  return out
}
