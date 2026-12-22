// Leituras públicas reais, lidas no servidor, sem chave. Mesmas fontes do Nautam Live:
// ONS (energia, CC BY 4.0) e SMTR (ônibus do Rio, CC BY 4.0).
// Se a fonte falhar, lança erro: nunca há valor substituto. Coordenadas não são usadas.
import { unstable_cache } from 'next/cache';

export type Leitura = { nome: string; valor: number; unidade: string; maximo: number; observadoEm: string };
export type Fonte = { ok: true; leituras: Leitura[] } | { ok: false; erro: string };

const TIMEOUT_MS = 8_000;
const UA = 'nautam-demo/1.0 (Hubstry)';

const ONS_BUCKET = 'ons-aws-prod-opendata';
const ONS_PREFIXO = 'dataset/balanco_energia_subsistema_ho';
const ONS_IDADE_MAXIMA_MS = 72 * 3_600_000;
// Coluna do CSV, nome e máximo da faixa em MWmed (mesmas faixas de server/src/live/protocolo.ts).
const ONS_SERIES = [
  { coluna: 7, nome: 'Carga', maximo: 110_000 },
  { coluna: 3, nome: 'Geração hidráulica', maximo: 80_000 },
  { coluna: 5, nome: 'Geração eólica', maximo: 30_000 },
  { coluna: 6, nome: 'Geração solar', maximo: 30_000 },
];

const SMTR_BASE = 'https://its.mobilidade.rio/v1/geolocalizacao/veiculos';
export const SMTR_LINHA = '483';
const SMTR_IDADE_MAXIMA_MS = 240_000;
const SMTR_FUTURO_MS = 10_000;

export function interpretarOns(texto: string, agora: Date): Leitura[] {
  const linha = texto.split('\n').map((l) => l.replace(/\r$/, '').split(';'))
    .filter((c) => c.length === 9 && c[0].trim() === 'SIN').at(-1);
  // din_instante vem no horário de Brasília (UTC-3, sem horário de verão desde 2019).
  const quando = linha ? new Date(`${linha[2].trim().replace(' ', 'T')}-03:00`) : null;
  if (!linha || !quando || Number.isNaN(quando.getTime())) throw new Error('ONS: arquivo sem linha válida do SIN');
  if (agora.getTime() - quando.getTime() > ONS_IDADE_MAXIMA_MS) throw new Error('ONS: última leitura é antiga');
  const leituras = ONS_SERIES.filter((s) => linha[s.coluna].trim() !== '' && Number.isFinite(Number(linha[s.coluna])))
    .map((s) => ({ nome: s.nome, valor: Number(linha[s.coluna]), unidade: 'MWmed', maximo: s.maximo, observadoEm: quando.toISOString() }));
  if (!leituras.length) throw new Error('ONS: linha sem valores numéricos');
  return leituras;
}

async function lerOns(): Promise<Leitura[]> {
  const agora = new Date();
  const pedir = (url: string) => fetch(url, {
    headers: { Range: 'bytes=-8192', 'User-Agent': UA }, redirect: 'manual', cache: 'no-store', signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  // Na virada do ano o arquivo novo pode ainda não existir: tenta o ano anterior.
  for (const ano of [agora.getUTCFullYear(), agora.getUTCFullYear() - 1]) {
    const caminho = `${ONS_PREFIXO}/BALANCO_ENERGIA_SUBSISTEMA_${ano}.csv`;
    let r = await pedir(`https://${ONS_BUCKET}.s3.amazonaws.com/${caminho}`);
    // O S3 responde 301 sem Location; a região certa vem no cabeçalho.
    const regiao = r.headers.get('x-amz-bucket-region');
    if ((r.status === 301 || r.status === 307) && regiao) r = await pedir(`https://${ONS_BUCKET}.s3.${regiao}.amazonaws.com/${caminho}`);
    if (r.status === 404 || r.status === 403) continue;
    if (!r.ok) throw new Error(`ONS: HTTP ${r.status}`);
    return interpretarOns(await r.text(), agora);
  }
  throw new Error('ONS: nenhum arquivo disponível');
}

type Registro = { id_veiculo?: unknown; fornecedor?: unknown; servico?: unknown; velocidade?: unknown; datetime?: unknown };

// Um registro por ônibus: o mais recente; em empate, fornecedor em ordem alfabética e menor velocidade.
export function interpretarSmtr(envelope: unknown, agora: Date): Leitura[] {
  const e = envelope as { data?: unknown; next_cursor?: unknown } | null;
  if (!e || !Array.isArray(e.data)) throw new Error('SMTR: resposta fora do formato esperado');
  if (e.next_cursor) throw new Error('SMTR: resposta incompleta');
  const melhor = new Map<string, { t: number; f: string; v: number }>();
  for (const r of e.data as Registro[]) {
    if (!r || typeof r.id_veiculo !== 'string' || typeof r.velocidade !== 'number' || typeof r.datetime !== 'string') continue;
    const t = new Date(r.datetime).getTime();
    const idade = agora.getTime() - t;
    if (r.servico !== SMTR_LINHA || !(r.velocidade >= 0) || !(idade <= SMTR_IDADE_MAXIMA_MS && idade >= -SMTR_FUTURO_MS)) continue;
    const novo = { t, f: String(r.fornecedor ?? ''), v: r.velocidade };
    const m = melhor.get(r.id_veiculo);
    if (!m || novo.t > m.t || (novo.t === m.t && (novo.f < m.f || (novo.f === m.f && novo.v < m.v)))) melhor.set(r.id_veiculo, novo);
  }
  if (!melhor.size) throw new Error('SMTR: nenhum ônibus com telemetria atual na linha');
  return [...melhor].sort(([a], [b]) => (a < b ? -1 : 1)).slice(0, 12)
    .map(([id, m]) => ({ nome: `Ônibus ${id}`, valor: m.v, unidade: 'km/h', maximo: 100, observadoEm: new Date(m.t).toISOString() }));
}

async function lerSmtr(): Promise<Leitura[]> {
  const agora = new Date();
  // Último minuto fechado e publicado pela fonte.
  const minuto = new Date(Math.floor(agora.getTime() / 60_000) * 60_000 - 120_000);
  const q = new URLSearchParams({ sistema: 'sppo', servico: SMTR_LINHA, minuto_utc: minuto.toISOString().replace('.000Z', 'Z'), limit: '5000' });
  const r = await fetch(`${SMTR_BASE}?${q}`, {
    headers: { Accept: 'application/json', 'User-Agent': UA }, redirect: 'error', cache: 'no-store', signal: AbortSignal.timeout(TIMEOUT_MS),
  });
  if (!r.ok) throw new Error(`SMTR: HTTP ${r.status}`);
  return interpretarSmtr(await r.json(), agora);
}

// O cache só guarda sucesso: uma falha é tentada de novo na próxima visita.
const onsEmCache = unstable_cache(lerOns, ['ons-sin'], { revalidate: 900 });
const smtrEmCache = unstable_cache(lerSmtr, ['smtr-483'], { revalidate: 60 });

// O cache pode devolver uma leitura vencida enquanto se renova; nesse caso, lê a fonte na hora.
const atual = (emCache: () => Promise<Leitura[]>, ler: () => Promise<Leitura[]>, maximoMs: number) => async () => {
  const l = await emCache();
  const maisNova = Math.max(...l.map((x) => Date.parse(x.observadoEm)));
  return Date.now() - maisNova > maximoMs ? ler() : l;
};

const segura = (f: () => Promise<Leitura[]>): Promise<Fonte> =>
  f().then((leituras) => ({ ok: true as const, leituras }), (e) => {
    console.error(e);
    return { ok: false as const, erro: 'Fonte pública indisponível agora.' };
  });

export const energia = () => segura(atual(onsEmCache, lerOns, ONS_IDADE_MAXIMA_MS));
export const onibus = () => segura(atual(smtrEmCache, lerSmtr, SMTR_IDADE_MAXIMA_MS + 60_000));
