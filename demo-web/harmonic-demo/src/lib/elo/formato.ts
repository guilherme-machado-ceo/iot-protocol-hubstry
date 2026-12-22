// Porte de nautam_elo/arvore.py e nautam_elo/formato.py. A igualdade com o Python é
// verificada em testes/paridade.test.ts, nos dois sentidos, a cada mudança.
import plano from './portos.json' with { type: 'json' };

export const TAXA = 48_000;
export const F0 = 2_400;
export const DUR = { varredura: 0.1, pausa: 0.02, piloto: 0.2, valor: 0.2, simbolo: 0.04 };
export const N_SIMBOLOS = 17;
export const DUR_QUADRO = DUR.varredura + DUR.pausa + DUR.piloto + DUR.valor + N_SIMBOLOS * DUR.simbolo;
const VARREDURA_HZ = [1_000, 5_000];
const GUARDA = 0.1;
const VERSAO = 1;
const N = 16;

export type Fracao = { a: number; b: number };
export type NomeGrandeza = 'temperatura' | 'vento';
export type Sensor = {
  pais: string; porto: string; estacao: string; grandeza: NomeGrandeza; minimo: number; maximo: number;
  razaoPais: Fracao; razaoPorto: Fracao; razao: Fracao; de: Fracao; ate: Fracao;
};

export const valorDe = (f: Fracao) => f.a / f.b;
export const escrever = (f: Fracao) => (f.b === 1 ? `${f.a}` : `${f.a}/${f.b}`);
const ler = (t: string): Fracao => { const [a, b = 1] = t.split('/').map(Number); return { a, b }; };

export const ALFABETO = '1/2 5/8 3/4 7/8 1 9/8 5/4 11/8 3/2 13/8 7/4 15/8 2 15/7 16/7 5/2'
  .split(' ').map((t) => valorDe(ler(t)));

type No = { caminho: string; meio: Fracao; de: Fracao; ate: Fracao };

function percorrer(): Map<string, No> {
  const nos = new Map<string, No>();
  const pilha = [{ caminho: '', de: { a: 0, b: 1 }, ate: { a: 1, b: 0 } }];
  for (let n = pilha.pop(); n; n = pilha.pop()) {
    const meio = { a: n.de.a + n.ate.a, b: n.de.b + n.ate.b };
    if (Math.max(meio.a, meio.b) > N) continue;
    nos.set(n.caminho, { ...n, meio });
    pilha.push({ caminho: `${n.caminho}E`, de: n.de, ate: meio }, { caminho: `${n.caminho}D`, de: meio, ate: n.ate });
  }
  return nos;
}

export const NOS = percorrer();
const CAMINHOS = new Map([...NOS.values()].map((n) => [escrever(n.meio), n.caminho]));

function caminhoDe(f: Fracao): string {
  const c = CAMINHOS.get(escrever(f));
  if (c === undefined) throw new Error(`${escrever(f)} não está no H16`);
  return c;
}

const GRANDEZAS = [
  { lado: 'E', grandeza: 'temperatura', minimo: -20, maximo: 60 },
  { lado: 'D', grandeza: 'vento', minimo: 0, maximo: 80 },
] as const;

function sensoresDoPorto(pais: { nome: string; razao: string }, porto: { nome: string; estacao: string; razao: string }): Sensor[] {
  const razaoPais = ler(pais.razao), razaoPorto = ler(porto.razao);
  const base = caminhoDe(razaoPorto);
  if (base === caminhoDe(razaoPais) || !base.startsWith(caminhoDe(razaoPais))) throw new Error(`${porto.nome} fora do galho`);
  return GRANDEZAS.map(({ lado, ...g }) => {
    const no = NOS.get(base + lado);
    if (!no || no.ate.b === 0) throw new Error(`${porto.nome}: intervalo sem limite`);
    return { pais: pais.nome, porto: porto.nome, estacao: porto.estacao, ...g, razaoPais, razaoPorto, razao: no.meio, de: no.de, ate: no.ate };
  });
}

// Do grave para o agudo; os intervalos não se sobrepõem.
export const SENSORES: Sensor[] = plano.paises
  .flatMap((pais) => pais.portos.flatMap((porto) => sensoresDoPorto(pais, porto)))
  .sort((x, y) => valorDe(x.de) - valorDe(y.de));

export function valorParaRazao(s: Sensor, valor: number): number {
  if (!(valor >= s.minimo && valor <= s.maximo)) throw new Error('valor fora da faixa');
  const lo = valorDe(s.de), hi = valorDe(s.ate);
  return lo + (hi - lo) * (GUARDA + ((1 - 2 * GUARDA) * (valor - s.minimo)) / (s.maximo - s.minimo));
}

export function razaoParaValor(s: Sensor, razao: number): number {
  const lo = valorDe(s.de), hi = valorDe(s.ate);
  return s.minimo + (((razao - lo) / (hi - lo) - GUARDA) / (1 - 2 * GUARDA)) * (s.maximo - s.minimo);
}

export const sensorPeloTom = (razao: number) =>
  SENSORES.find((s) => valorDe(s.de) < razao && razao < valorDe(s.ate)) ?? null;

const bitsDe = (v: number, n: number) => Array.from({ length: n }, (_, i) => Math.floor(v / 2 ** (n - 1 - i)) % 2);
const inteiroDe = (bits: number[]) => bits.reduce((n, b) => n * 2 + b, 0);

export function crc16(bits: number[]): number {
  let crc = 0xffff;
  for (const bit of bits) {
    const topo = (crc >> 15) & 1;
    crc = (crc << 1) & 0xffff;
    if (topo ^ bit) crc ^= 0x1021;
  }
  return crc;
}

export function codificar(razao: Fracao, minutoUnix: number, valor: number): number[] {
  const corpo = [...bitsDe(VERSAO, 4), ...bitsDe(razao.a - 1, 4), ...bitsDe(razao.b - 1, 4), ...bitsDe(minutoUnix, 28), ...bitsDe(valor + 2048, 12)];
  const todos = [...corpo, ...bitsDe(crc16(corpo), 16)];
  return Array.from({ length: N_SIMBOLOS }, (_, i) => inteiroDe(todos.slice(i * 4, i * 4 + 4)));
}

export type Dados = { razao: Fracao; minutoUnix: number; valor: number };

// null quando a verificação de erro não confere.
export function decodificar(simbolos: number[]): Dados | null {
  const bits = simbolos.flatMap((s) => bitsDe(s, 4));
  const corpo = bits.slice(0, -16);
  if (crc16(corpo) !== inteiroDe(bits.slice(-16)) || inteiroDe(corpo.slice(0, 4)) !== VERSAO) return null;
  return {
    razao: { a: inteiroDe(corpo.slice(4, 8)) + 1, b: inteiroDe(corpo.slice(8, 12)) + 1 },
    minutoUnix: inteiroDe(corpo.slice(12, 40)), valor: inteiroDe(corpo.slice(40, 52)) - 2048,
  };
}

// Subida e descida de 3 ms, para não gerar estalo.
export function suavizar(onda: Float64Array): Float64Array {
  const r = Math.floor(0.003 * TAXA);
  for (let i = 0; i < r; i++) {
    const g = 0.5 - 0.5 * Math.cos((Math.PI * i) / r);
    onda[i] *= g;
    onda[onda.length - 1 - i] *= g;
  }
  return onda;
}

export function varredura(): Float64Array {
  const [f1, f2] = VARREDURA_HZ;
  return suavizar(Float64Array.from({ length: Math.round(DUR.varredura * TAXA) }, (_, i) => {
    const t = i / TAXA;
    return Math.sin(2 * Math.PI * (f1 * t + ((f2 - f1) * t * t) / (2 * DUR.varredura)));
  }));
}
