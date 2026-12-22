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

const campos = (l: string) => l.replace(/\r$/, '').split(';');
const doSin = (c: string[]) => c.length === 9 && c[0].trim() === 'SIN';

function linhaDoSin(texto: string): string[] {
  const linha = texto.split('\n').map(campos).filter(doSin).at(-1);
  if (!linha) throw new Error('ONS: arquivo sem linha do SIN');
  return linha;
}

const numeroOuNulo = (s: string) => (s.trim() !== '' && Number.isFinite(Number(s)) ? Number(s) : null);

export function interpretarOns(texto: string, agora: Date): Leitura[] {
  const linha = linhaDoSin(texto);
  // din_instante vem no horário de Brasília (UTC-3, sem horário de verão desde 2019).
  const quando = new Date(`${linha[2].trim().replace(' ', 'T')}-03:00`);
  const idade = agora.getTime() - quando.getTime();
  if (idade < 0) throw new Error('ONS: leitura com data futura');
  // A comparação também recusa data inválida (NaN).
  if (!(idade <= ONS_IDADE_MAXIMA_MS)) throw new Error('ONS: última leitura é antiga ou sem data');
  const leituras = ONS_SERIES.flatMap((s) => {
    const valor = numeroOuNulo(linha[s.coluna]);
    return valor === null ? [] : [{ nome: s.nome, valor, unidade: 'MWmed', maximo: s.maximo, observadoEm: quando.toISOString() }];
  });
  if (!leituras.length) throw new Error('ONS: linha sem valores numéricos');
  return leituras;
}

const pedirOns = (url: string) => fetch(url, {
  headers: { Range: 'bytes=-8192', 'User-Agent': UA }, redirect: 'manual', cache: 'no-store', signal: AbortSignal.timeout(TIMEOUT_MS),
});

async function baixarOns(ano: number): Promise<Response> {
  const caminho = `${ONS_PREFIXO}/BALANCO_ENERGIA_SUBSISTEMA_${ano}.csv`;
  const r = await pedirOns(`https://${ONS_BUCKET}.s3.amazonaws.com/${caminho}`);
  // O S3 responde 301 sem Location; a região certa vem no cabeçalho.
  const regiao = r.headers.get('x-amz-bucket-region');
  return [301, 307].includes(r.status) && regiao ? pedirOns(`https://${ONS_BUCKET}.s3.${regiao}.amazonaws.com/${caminho}`) : r;
}

async function lerOns(): Promise<Leitura[]> {
  const agora = new Date();
  const ano = agora.getUTCFullYear();
  let r = await baixarOns(ano);
  // Na virada do ano o arquivo novo pode ainda não existir: tenta o ano anterior.
  if ([403, 404].includes(r.status)) r = await baixarOns(ano - 1);
  if (!r.ok) throw new Error(`ONS: HTTP ${r.status}`);
  return interpretarOns(await r.text(), agora);
}

type Posicao = { id: string; t: number; v: number; f: string };

function registrosDe(envelope: unknown): unknown[] {
  const e = envelope as { data?: unknown; next_cursor?: unknown } | null;
  if (!Array.isArray(e?.data)) throw new Error('SMTR: resposta fora do formato esperado');
  if (e.next_cursor) throw new Error('SMTR: resposta incompleta');
  return e.data;
}

function posicaoDe(bruto: unknown): Posicao[] {
  const r = (bruto ?? {}) as Record<string, unknown>;
  const tipos = [typeof r.id_veiculo, typeof r.datetime, typeof r.velocidade].join();
  if (tipos !== 'string,string,number' || r.servico !== SMTR_LINHA) return [];
  return [{ id: r.id_veiculo as string, t: Date.parse(r.datetime as string), v: r.velocidade as number, f: String(r.fornecedor ?? '') }];
}

const texto = (a: string, b: string) => Number(a > b) - Number(a < b);
// Mais recente primeiro; em empate, fornecedor em ordem alfabética e menor velocidade.
const melhorPrimeiro = (a: Posicao, b: Posicao) => b.t - a.t || texto(a.f, b.f) || a.v - b.v;

export function interpretarSmtr(envelope: unknown, agora: Date): Leitura[] {
  const atualEValida = (p: Posicao) => {
    const idade = agora.getTime() - p.t;
    return p.v >= 0 && idade <= SMTR_IDADE_MAXIMA_MS && idade >= -SMTR_FUTURO_MS;
  };
  const posicoes = registrosDe(envelope).flatMap(posicaoDe).filter(atualEValida).sort(melhorPrimeiro);
  if (!posicoes.length) throw new Error('SMTR: nenhum ônibus com telemetria atual na linha');
  const vistos = new Set<string>();
  const umPorOnibus = posicoes.filter((p) => !vistos.has(p.id) && vistos.add(p.id));
  return umPorOnibus.sort((a, b) => texto(a.id, b.id)).slice(0, 12)
    .map((p) => ({ nome: `Ônibus ${p.id}`, valor: p.v, unidade: 'km/h', maximo: 100, observadoEm: new Date(p.t).toISOString() }));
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
