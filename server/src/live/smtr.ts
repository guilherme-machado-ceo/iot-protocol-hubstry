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
  registrosNoInstante: number
  divergenciaVelocidade: number | null // |Δv| máximo entre os registros do mesmo instante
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
const ordemTexto = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0)

type Valido = { r: z.infer<typeof Registro>; dt: Date; srv: Date | null; v: number }
type Checagem = { ok: true; valido: Valido } | { ok: false; motivo: MotivoRejeicao }

const dentroDoMunicipio = (lat: number, lon: number) =>
  lat >= BBOX_RIO.latMin && lat <= BBOX_RIO.latMax && lon >= BBOX_RIO.lonMin && lon <= BBOX_RIO.lonMax

function ehFuturo(dt: Date, srv: Date | null, coletadoEm: Date): boolean {
  const limite = Math.min(srv ? srv.getTime() : Infinity, coletadoEm.getTime()) + SMTR_FUTURO_TOLERANCIA_S * 1000
  return dt.getTime() > limite
}

// Uma regra por linha, na ordem documentada; devolve o primeiro motivo de rejeição.
const velocidadeValida = (v: number | null): v is number => v != null && Number.isFinite(v) && v >= 0
const rejeicao = (motivo: MotivoRejeicao): Checagem => ({ ok: false, motivo })

function checarInstantes(r: z.infer<typeof Registro>, coletadoEm: Date): MotivoRejeicao | { dt: Date; srv: Date | null } {
  const dt = instante(r.datetime), srv = instante(r.datetime_servidor)
  if (!dt || srv === undefined) return 'instante_invalido'
  return ehFuturo(dt, srv, coletadoEm) ? 'futuro' : { dt, srv }
}

export function checarRegistro(bruto: unknown, servico: string, coletadoEm: Date): Checagem {
  const p = Registro.safeParse(bruto)
  if (!p.success) return rejeicao('esquema')
  const r = p.data
  if (r.servico !== servico) return rejeicao('outra_linha')
  const t = checarInstantes(r, coletadoEm)
  if (typeof t === 'string') return rejeicao(t)
  if (!dentroDoMunicipio(r.latitude, r.longitude)) return rejeicao('fora_do_municipio')
  if (!velocidadeValida(r.velocidade)) return rejeicao('velocidade_invalida')
  return { ok: true, valido: { r, dt: t.dt, srv: t.srv, v: r.velocidade } }
}

// Deduplicação de um veículo: instante mais recente; empate, fornecedor em ordem alfabética.
// Ordem total entre registros do mesmo veículo no mesmo instante (R04):
// 1) fornecedor em ordem alfabética; 2) menor velocidade; 3) datetime_servidor
// mais antigo (nulo por último). É uma convenção para o resultado não depender
// da ordem de chegada; não indica qual registro é fisicamente mais exato.
// Registros que empatam nos três critérios produzem a mesma leitura.
const srvMs = (x: Valido) => (x.srv ? x.srv.getTime() : Infinity)
function ordemDesempate(a: Valido, b: Valido): number {
  return ordemTexto(a.r.fornecedor, b.r.fornecedor) || a.v - b.v || srvMs(a) - srvMs(b)
}

function escolherLeitura(id: string, lista: Valido[], coletadoEm: Date): LeituraSmtr {
  const t = Math.max(...lista.map((x) => x.dt.getTime()))
  const noInstante = lista.filter((x) => x.dt.getTime() === t).sort(ordemDesempate)
  const e = noInstante[0]
  const forn = new Set(noInstante.map((x) => x.r.fornecedor)).size
  const vs = noInstante.map((x) => x.v)
  const idade = (coletadoEm.getTime() - t) / 1000
  return {
    idVeiculo: id, fornecedor: e.r.fornecedor, velocidade: e.v, observedAt: e.dt, datetimeServidor: e.srv,
    latenciaFonteS: e.srv ? (e.srv.getTime() - t) / 1000 : null, idadeIngestaoS: idade, antiga: idade > SMTR_IDADE_MAXIMA_S,
    fornecedoresNoInstante: forn, registrosNoInstante: noInstante.length,
    // Divergência entre todos os registros do instante, do mesmo fornecedor ou não.
    divergenciaVelocidade: noInstante.length > 1 ? Math.max(...vs) - Math.min(...vs) : null,
  }
}

// Processamento puro (testável com fixtures reais): valida, filtra e deduplica.
export function processarRegistros(brutos: unknown[], servico: string, coletadoEm: Date) {
  const rejeitadas: Partial<Record<MotivoRejeicao, number>> = {}
  const porVeiculo = new Map<string, Valido[]>()
  for (const bruto of brutos) {
    const c = checarRegistro(bruto, servico, coletadoEm)
    if (!c.ok) { rejeitadas[c.motivo] = (rejeitadas[c.motivo] ?? 0) + 1; continue }
    const id = c.valido.r.id_veiculo
    porVeiculo.set(id, [...(porVeiculo.get(id) ?? []), c.valido])
  }
  const leituras = [...porVeiculo.keys()].sort(ordemTexto).map((id) => escolherLeitura(id, porVeiculo.get(id)!, coletadoEm))
  const divergencias = leituras.filter((l) => (l.divergenciaVelocidade ?? 0) > 0).length
  return { leituras, rejeitadas, divergencias }
}

// Lê todas as páginas do minuto, com um único timeout para a coleta inteira.
async function buscarPaginas(f: Fetch, servico: string, minuto: Date) {
  const sinal = AbortSignal.timeout(SMTR_TIMEOUT_MS)
  const brutos: unknown[] = []
  let provedores: Record<string, string> = {}
  let paginas = 0
  let cursor: string | null | undefined
  do {
    const q = new URLSearchParams({ sistema: MAPA_MOBILIDADE.sistema, servico, minuto_utc: minuto.toISOString().replace('.000Z', 'Z'), limit: '5000' })
    if (cursor) q.set('cursor', cursor)
    const r = await f(`${SMTR_BASE}?${q}`, { headers: { Accept: 'application/json', 'User-Agent': 'nautam-live/1.0 (Hubstry)' }, signal: sinal, redirect: 'error' })
    if (!r.ok) throw Object.assign(new Error(`SMTR: HTTP ${r.status}`), { paginas })
    const env = Envelope.parse(await r.json())
    paginas++
    brutos.push(...env.data)
    provedores = env.providers_status ?? provedores
    cursor = env.next_cursor
  } while (cursor && paginas < SMTR_MAX_PAGINAS)
  if (cursor) throw Object.assign(new Error(`SMTR: mais de ${SMTR_MAX_PAGINAS} páginas`), { paginas })
  return { brutos, provedores, paginas }
}

const paginasAntesDoErro = (err: unknown) => (err as { paginas?: number }).paginas ?? 0

// Mensagem curta, sem corpo da resposta (que traria coordenadas).
const mensagemDeErro = (err: unknown) =>
  err instanceof z.ZodError ? 'SMTR: envelope fora do esquema' : (err instanceof Error ? err.message : String(err)).slice(0, 200)

function resultadoVazio(servico: string, minuto: Date, agora: Date): ResultadoSmtr {
  return {
    fonte: 'smtr', ok: false, erro: null, servico, minutoConsultado: minuto.toISOString(), coletadoEm: agora.toISOString(),
    paginas: 0, duracaoMs: 0, provedores: {}, registros: 0, veiculosNaLinha: 0, rejeitadas: {}, divergencias: 0, leituras: [],
  }
}

export async function coletarSMTR(f: Fetch = fetch, agora = new Date(), servico: string = MAPA_MOBILIDADE.servico): Promise<ResultadoSmtr> {
  const minuto = minutoConsultado(agora)
  const t0 = Date.now()
  const out = resultadoVazio(servico, minuto, agora)
  try {
    const { brutos, provedores, paginas } = await buscarPaginas(f, servico, minuto)
    // A idade na ingestão usa o instante real da coleta, não o minuto consultado.
    const coletadoEm = new Date(agora.getTime() + (Date.now() - t0))
    const p = processarRegistros(brutos, servico, coletadoEm)
    Object.assign(out, { ok: true, paginas, provedores, coletadoEm: coletadoEm.toISOString(), registros: brutos.length,
      veiculosNaLinha: p.leituras.length, rejeitadas: p.rejeitadas, divergencias: p.divergencias, leituras: p.leituras })
  } catch (err) {
    Object.assign(out, { erro: mensagemDeErro(err), paginas: paginasAntesDoErro(err) })
  }
  out.duracaoMs = Date.now() - t0
  return out
}
