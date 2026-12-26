// Lê o METAR da NOAA no servidor, sem chave. Uma consulta a cada 5 minutos, no máximo.
import { unstable_cache } from 'next/cache';
import { SENSORES } from './formato.ts';
import { validar, type Registro, type Situacao } from './validacao.ts';

export const ESTACOES = [...new Set(SENSORES.map((s) => s.estacao))];
const URL_METAR = `https://aviationweather.gov/api/data/metar?ids=${ESTACOES.join(',')}&format=json`;

async function baixar(): Promise<Registro[]> {
  const r = await fetch(URL_METAR, { headers: { 'User-Agent': 'nautam-latam/1.0 (+https://hubstry.dev)' }, cache: 'no-store', signal: AbortSignal.timeout(8_000) });
  if (!r.ok) throw new Error(`METAR: HTTP ${r.status}`);
  const lista: unknown = await r.json();
  if (!Array.isArray(lista)) throw new Error('METAR: formato inesperado');
  return lista.filter((x) => x && typeof x === 'object')
    .map(({ icaoId, obsTime, temp, wspd, rawOb }) => ({ icaoId, obsTime, temp, wspd, rawOb }));
}

const baixarComHora = async () => ({ baixadoEm: Date.now(), registros: await baixar() });
const emCache = unstable_cache(baixarComHora, ['metar-latam-2'], { revalidate: 300 });

// Depois de um tempo sem visitas, o cache entrega primeiro a cópia velha e só então
// se renova. Passado este prazo, a fonte é lida na hora; se falhar, vale a cópia.
const COPIA_MAXIMA_MS = 15 * 60_000;
async function atuais(): Promise<Registro[]> {
  const { baixadoEm, registros } = await emCache();
  if (Date.now() - baixadoEm <= COPIA_MAXIMA_MS) return registros;
  return baixar().catch((e) => {
    console.error(e);
    return registros;
  });
}

// A validade é conferida a cada visita: o cache nunca faz uma leitura vencida parecer atual.
export async function lerPortos(): Promise<Record<string, Situacao> | null> {
  try {
    return validar(await atuais(), ESTACOES, Date.now() / 1000);
  } catch (e) {
    console.error(e);
    return null;
  }
}
