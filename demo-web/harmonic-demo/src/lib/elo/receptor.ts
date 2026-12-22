// Receptor: recebe só os bytes de um arquivo WAV. Não importa o transmissor nem a fonte.
import { espectro, fft } from './fft.ts';
import {
  ALFABETO, decodificar, DUR, DUR_QUADRO, escrever, F0, N_SIMBOLOS, razaoParaValor, SENSORES, sensorPeloTom, TAXA,
  valorDe, varredura, type Dados, type Sensor,
} from './formato.ts';

const LIMIAR = 0.08;
const TOLERANCIA = 1;
const FOLGA = 0.01;

export type Motivo = 'crc' | 'endereco' | 'galho' | 'valor';
export type Quadro = {
  inicioS: number; pilotoHz: number; razaoDoTom: number;
  // Parcial: lido só do tom, sem verificação de erro. Pode estar errado.
  sensorDoTom: Sensor | null; valorDoTom: number | null;
  dados: Dados | null;
  // Integral: CRC conferido e tom de acordo com os dados.
  integral: boolean; motivo: Motivo | null;
};

export function lerWav(buf: ArrayBuffer): Float64Array {
  const v = new DataView(buf);
  const formato = [v.getUint16(22, true), v.getUint32(24, true), v.getUint16(34, true)].join();
  if (formato !== `1,${TAXA},16`) throw new Error('WAV: use 48 kHz, mono, 16 bits');
  return Float64Array.from({ length: Math.floor((buf.byteLength - 44) / 2) }, (_, i) => v.getInt16(44 + i * 2, true) / 32768);
}

function correlacionar(audio: Float64Array, ref: Float64Array): Float64Array {
  const n = 2 ** Math.ceil(Math.log2(audio.length + ref.length));
  const ar = new Float64Array(n), ai = new Float64Array(n), br = new Float64Array(n), bi = new Float64Array(n);
  ar.set(audio); br.set(ref);
  fft(ar, ai); fft(br, bi);
  for (let i = 0; i < n; i++) {
    const r = ar[i] * br[i] + ai[i] * bi[i], m = ai[i] * br[i] - ar[i] * bi[i];
    ar[i] = r; ai[i] = -m; // conjugado: a FFT direta serve de inversa
  }
  fft(ar, ai);
  return ar.subarray(0, audio.length - ref.length + 1).map((x) => x / n);
}

export function localizar(audio: Float64Array): number[] {
  const ref = varredura();
  if (audio.length < ref.length) return [];
  const nota = correlacionar(audio, ref);
  const energiaRef = ref.reduce((s, x) => s + x * x, 0);
  const acum = new Float64Array(audio.length + 1);
  audio.forEach((x, i) => { acum[i + 1] = acum[i] + x * x; });
  for (let i = 0; i < nota.length; i++) nota[i] = Math.abs(nota[i]) / Math.sqrt(Math.max(acum[i + ref.length] - acum[i], 1e-9) * energiaRef);
  const minimo = Math.floor(DUR_QUADRO * TAXA);
  const inicios: number[] = [];
  for (;;) {
    let melhor = 0;
    for (let i = 1; i < nota.length; i++) if (nota[i] > nota[melhor]) melhor = i;
    if (!(nota[melhor] >= LIMIAR)) return inicios.sort((a, b) => a - b);
    inicios.push(melhor);
    nota.fill(0, Math.max(0, melhor - minimo), melhor + minimo);
  }
}

function pico(trecho: Float64Array, lo: number, hi: number): number {
  const n = 2 ** 18, esp = espectro(trecho, n);
  const i0 = Math.max(1, Math.floor((lo * n) / TAXA)), i1 = Math.ceil((hi * n) / TAXA);
  let i = i0;
  for (let k = i0; k <= i1; k++) if (esp[k] > esp[i]) i = k;
  const [a, b, c] = [esp[i - 1], esp[i], esp[i + 1]].map((x) => Math.log(x + 1e-30));
  const d = a - 2 * b + c;
  return ((i + (d ? (0.5 * (a - c)) / d : 0)) * TAXA) / n;
}

const energiaNoTom = (trecho: Float64Array, freq: number) => {
  let r = 0, m = 0;
  for (let i = 0; i < trecho.length; i++) {
    const fase = (2 * Math.PI * freq * i) / TAXA;
    r += trecho[i] * Math.cos(fase); m += trecho[i] * Math.sin(fase);
  }
  return Math.hypot(r, m);
};

function lerSimbolo(trecho: Float64Array, piloto: number): number {
  const e = ALFABETO.map((r) => energiaNoTom(trecho, r * piloto));
  return e.indexOf(Math.max(...e));
}

function confrontar(dados: Dados | null, sensor: Sensor | null, valor: number | null): Motivo | null {
  if (!dados) return 'crc';
  const doEndereco = SENSORES.find((s) => escrever(s.razao) === `${dados.razao.a}/${dados.razao.b}`);
  if (!doEndereco) return 'endereco';
  if (doEndereco !== sensor || valor === null) return 'galho';
  return Math.abs(valor - dados.valor) > TOLERANCIA ? 'valor' : null;
}

function demodular(audio: Float64Array, inicio: number): Quadro | null {
  const seg = (t: number, d: number) => audio.subarray(Math.max(0, inicio + Math.floor(t * TAXA)), inicio + Math.floor((t + d) * TAXA));
  let t = DUR.varredura + DUR.pausa;
  if (inicio + DUR_QUADRO * 0.985 * TAXA > audio.length) return null; // quadro cortado
  const piloto = pico(seg(t + FOLGA, DUR.piloto - 2 * FOLGA), 0.97 * F0, 1.03 * F0);
  const escala = F0 / piloto;
  t = (t + DUR.piloto) * escala;
  const faixa = [valorDe(SENSORES[0].de) * piloto, valorDe(SENSORES[SENSORES.length - 1].ate) * piloto];
  const razaoDoTom = pico(seg(t + FOLGA, DUR.valor * escala - 2 * FOLGA), faixa[0], faixa[1]) / piloto;
  t += DUR.valor * escala;
  const simbolos = Array.from({ length: N_SIMBOLOS }, (_, k) =>
    lerSimbolo(seg(t + (k * DUR.simbolo + 0.003) * escala, (DUR.simbolo - 0.006) * escala), piloto));
  const sensorDoTom = sensorPeloTom(razaoDoTom);
  const valorDoTom = sensorDoTom && razaoParaValor(sensorDoTom, razaoDoTom);
  const dados = decodificar(simbolos);
  const motivo = confrontar(dados, sensorDoTom, valorDoTom);
  return { inicioS: inicio / TAXA, pilotoHz: piloto, razaoDoTom, sensorDoTom, valorDoTom, dados, integral: motivo === null, motivo };
}

export function receber(wav: ArrayBuffer): Quadro[] {
  const audio = lerWav(wav);
  return localizar(audio).flatMap((i) => demodular(audio, i) ?? []);
}
