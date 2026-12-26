// Codec de símbolos do Nautam Elo v2, conforme spec/elo-v2.md.
// Implementa somente codificação e decodificação de símbolos (sem áudio e sem alterar a página).
import { crc16, escrever, NOS, type Fracao } from '../formato.ts';

export type { Fracao };
export { crc16, escrever };

export const N_DADOS = 13;
export const N_PARIDADE = 2;
export const N_SIMBOLOS = N_DADOS + N_PARIDADE;
export const VALORES = 81;
export const EPOCA = 29_934_720; // 2026-12-01T00:00Z em minutos Unix
export const BITS_MINUTO = 22;
export const MAX_DELTA_MINUTO = (1 << BITS_MINUTO) - 1; // 4.194.303
export const MAX_MINUTO = EPOCA + MAX_DELTA_MINUTO; // 34.129.023 (2034-11-21T17:03Z)

// As 159 razões do H16 em ordem estritamente crescente (1/16 até 16/1).
export const RAZOES: readonly Fracao[] = [...NOS.values()]
  .map((no) => no.meio)
  .sort((x, y) => x.a * y.b - y.a * x.b);

export const CODIGO_RESERVADO_INICIO = RAZOES.length * VALORES; // 12.879
export const CODIGO_RESERVADO_FIM = (1 << 14) - 1; // 16.383

const INDICE_DA_RAZAO = new Map<string, number>(
  RAZOES.map((r, i) => [`${r.a}/${r.b}`, i]),
);

export type Mensagem = {
  razao: Fracao;
  minutoUnix: number;
  passo: number;
};

// --- Aritmética em GF(16) com polinômio primitivo x^4 + x + 1 (0b10011) --------

const EXP: number[] = [1];
for (let i = 0; i < 14; i++) {
  const dobro = EXP[i] << 1;
  EXP.push(dobro & 16 ? dobro ^ 0b10011 : dobro);
}
const LOG = new Int8Array(16).fill(-1);
for (let i = 0; i < EXP.length; i++) LOG[EXP[i]] = i;

function vezes(a: number, b: number): number {
  if (a === 0 || b === 0) return 0;
  return EXP[(LOG[a] + LOG[b]) % 15];
}

function exigirInteiro(valor: number, minimo: number, maximo: number, erro: string): void {
  const naFaixa = valor >= minimo && valor <= maximo;
  if (!Number.isInteger(valor) || !naFaixa) throw new Error(erro);
}

function validarSimbolos(simbolos: readonly number[], esperado: number): void {
  if (simbolos.length !== esperado) {
    throw new Error(`esperados exatamente ${esperado} símbolos, recebidos ${simbolos.length}`);
  }
  // Array.from inclui posições ausentes, que forEach pularia.
  Array.from(simbolos).forEach((s, i) => exigirInteiro(s, 0, 15, `símbolo inválido na posição ${i}: ${s}`));
}

function sindromes(simbolos: readonly number[]): [number, number] {
  const s0 = simbolos.reduce((soma, c) => soma ^ c, 0);
  const s1 = simbolos.reduce((soma, c, i) => soma ^ vezes(c, EXP[i]), 0);
  return [s0, s1];
}

// --- Reed-Solomon (15, 13) em GF(16) -------------------------------------------

export function proteger(dados: readonly number[]): number[] {
  validarSimbolos(dados, N_DADOS);
  const [s0, s1] = sindromes(dados);
  const a = EXP[N_DADOS]; // 13
  const b = EXP[N_DADOS + 1]; // 9
  const invSoma = EXP[(15 - LOG[a ^ b]) % 15]; // inv(4) = 13
  const q = vezes(s1 ^ vezes(a, s0), invSoma);
  const p = s0 ^ q;
  return [...dados, p, q];
}

export function corrigir(simbolos: readonly number[]): number[] {
  validarSimbolos(simbolos, N_SIMBOLOS);
  const [s0, s1] = sindromes(simbolos);
  if (s0 === 0 && s1 === 0) return simbolos.slice(0, N_DADOS);
  if (s0 === 0 || s1 === 0) throw new Error('mais de um símbolo errado');
  const onde = (LOG[s1] - LOG[s0] + 15) % 15;
  const certo = [...simbolos];
  certo[onde] ^= s0;
  return certo.slice(0, N_DADOS);
}

// --- Bits e codec da mensagem --------------------------------------------------

function bitsDe(valor: number, n: number): number[] {
  exigirInteiro(valor, 0, 2 ** n - 1, `${valor} não cabe em ${n} bits`);
  const bits: number[] = new Array(n);
  for (let i = 0; i < n; i++) {
    bits[i] = Math.floor(valor / 2 ** (n - 1 - i)) % 2;
  }
  return bits;
}

function inteiroDe(bits: readonly number[]): number {
  let n = 0;
  for (let i = 0; i < bits.length; i++) n = n * 2 + bits[i];
  return n;
}

export function lerRazao(texto: string): Fracao {
  const partes = /^([1-9]\d*)(?:\/([1-9]\d*))?$/.exec(texto);
  if (!partes) throw new Error(`razão inválida: ${texto}`);
  return { a: Number(partes[1]), b: Number(partes[2] ?? 1) };
}

export function indiceDaRazao(razao: Fracao): number {
  const indice = INDICE_DA_RAZAO.get(`${razao.a}/${razao.b}`);
  if (indice === undefined) {
    throw new Error(`endereço fora do H16: ${razao.a}/${razao.b}`);
  }
  return indice;
}

export function codificar(m: Mensagem): number[] {
  exigirInteiro(m.passo, 0, VALORES - 1, 'valor fora da faixa do plano');
  exigirInteiro(m.minutoUnix, EPOCA, MAX_MINUTO, 'minuto fora da faixa suportada');
  const indice = indiceDaRazao(m.razao);
  const codigo = indice * VALORES + m.passo;
  const corpo = [...bitsDe(codigo, 14), ...bitsDe(m.minutoUnix - EPOCA, BITS_MINUTO)];
  const todos = [...corpo, ...bitsDe(crc16(corpo), 16)];
  const dados: number[] = new Array(N_DADOS);
  for (let i = 0; i < N_DADOS; i++) {
    dados[i] = inteiroDe(todos.slice(i * 4, i * 4 + 4));
  }
  return proteger(dados);
}

export function decodificar(simbolos: readonly number[]): Mensagem {
  const dados = corrigir(simbolos);
  const bits: number[] = [];
  for (const s of dados) bits.push(...bitsDe(s, 4));
  const corpo = bits.slice(0, 36);
  const crcLido = inteiroDe(bits.slice(36, 52));
  if (crc16(corpo) !== crcLido) {
    throw new Error('CRC não confere');
  }
  const codigo = inteiroDe(corpo.slice(0, 14));
  const indice = Math.floor(codigo / VALORES);
  const passo = codigo % VALORES;
  if (indice >= RAZOES.length) {
    throw new Error('endereço inexistente ou código reservado');
  }
  const minutoUnix = inteiroDe(corpo.slice(14, 36)) + EPOCA;
  return { razao: { ...RAZOES[indice] }, minutoUnix, passo };
}
