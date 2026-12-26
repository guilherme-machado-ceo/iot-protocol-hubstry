// Respostas das fontes para os testes da ingestão: SMTR com fixture real (precisão
// geográfica reduzida) ou com falha; ONS com uma linha recente; OpenAQ ausente.
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'
import type { Fetch } from '../../src/live/tipos'

const DIR = join(__dirname, '..', 'fixtures', 'smtr')
export const SMTR = JSON.parse(readFileSync(join(DIR, readdirSync(DIR).filter((n) => n.endsWith('.json')).sort()[0]), 'utf8'))
// O job roda 2 min e alguns segundos depois do minuto consultado, como em produção.
export const AGORA = new Date(new Date(SMTR.minuto_utc).getTime() + 2 * 60_000 + 20_000)

const CAUDA = `SIN;SISTEMA INTERLIGADO NACIONAL;${new Date(AGORA.getTime() - 30 * 3_600_000 - 3 * 3_600_000).toISOString().slice(0, 13).replace('T', ' ')}:00:00;51080.512;11371.368;11567.566;0.0;74019.45;0.0\n`

const pendente = (init?: RequestInit) =>
  new Promise<Response>((_, rej) => init!.signal!.addEventListener('abort', () => rej(new DOMException('timeout', 'TimeoutError'))))
const RESPOSTA_SMTR = {
  ok: () => Response.json(SMTR),
  falha: () => new Response('erro', { status: 502 }),
  lenta: (init?: RequestInit) => pendente(init),
}
export function fetchCom(smtr: keyof typeof RESPOSTA_SMTR): Fetch {
  return (async (url: string | URL, init?: RequestInit) => {
    const u = String(url)
    if (u.startsWith('https://its.mobilidade.rio/')) return RESPOSTA_SMTR[smtr](init)
    return u.includes('BALANCO_ENERGIA_SUBSISTEMA_') ? new Response(CAUDA, { status: 206 }) : new Response('nf', { status: 404 })
  }) as unknown as Fetch
}
