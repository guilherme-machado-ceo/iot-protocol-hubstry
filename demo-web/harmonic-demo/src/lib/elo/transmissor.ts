// Transmissor: uma leitura vira um arquivo de áudio WAV de 48 kHz e 16 bits.
import { ALFABETO, codificar, DUR, F0, suavizar, TAXA, valorParaRazao, varredura, type Sensor } from './formato.ts';

const AMPLITUDE = 0.5;
const MARGEM_S = 0.06;

function tom(freq: number, dur: number): Float64Array {
  return suavizar(Float64Array.from({ length: Math.round(dur * TAXA) }, (_, i) => Math.sin((2 * Math.PI * freq * i) / TAXA)));
}

export type Mensagem = { sensor: Sensor; minutoUnix: number; valor: number };

export function modular({ sensor, minutoUnix, valor }: Mensagem): Float64Array {
  const partes = [
    new Float64Array(MARGEM_S * TAXA), varredura(), new Float64Array(DUR.pausa * TAXA), tom(F0, DUR.piloto),
    tom(F0 * valorParaRazao(sensor, valor), DUR.valor),
    ...codificar({ razao: sensor.razao, minutoUnix, valor }).map((s) => tom(F0 * ALFABETO[s], DUR.simbolo)),
    new Float64Array(MARGEM_S * TAXA),
  ];
  const onda = new Float64Array(partes.reduce((n, p) => n + p.length, 0));
  let pos = 0;
  for (const p of partes) { onda.set(p, pos); pos += p.length; }
  return onda.map((v) => v * AMPLITUDE);
}

// Ruído branco gaussiano: emulação do canal, sempre declarada na tela.
export function comRuido(onda: Float64Array, snrDb: number | null, sorteio: () => number = Math.random): Float64Array {
  if (snrDb === null) return onda;
  const potencia = onda.reduce((s, v) => s + v * v, 0) / onda.length;
  const desvio = Math.sqrt(potencia / 10 ** (snrDb / 10));
  return onda.map((v) => v + desvio * Math.sqrt(-2 * Math.log(1 - sorteio())) * Math.cos(2 * Math.PI * sorteio()));
}

export function gravarWav(onda: Float64Array): ArrayBuffer {
  const pico = onda.reduce((m, v) => Math.max(m, Math.abs(v)), 0);
  const ganho = pico > 0.95 ? 0.95 / pico : 1; // baixa o volume em vez de cortar a onda
  const buf = new ArrayBuffer(44 + onda.length * 2);
  const v = new DataView(buf);
  const escreve = (pos: number, t: string) => [...t].forEach((c, i) => v.setUint8(pos + i, c.charCodeAt(0)));
  escreve(0, 'RIFF'); v.setUint32(4, 36 + onda.length * 2, true); escreve(8, 'WAVEfmt ');
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, TAXA, true); v.setUint32(28, TAXA * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true);
  escreve(36, 'data'); v.setUint32(40, onda.length * 2, true);
  onda.forEach((x, i) => v.setInt16(44 + i * 2, Math.round(x * ganho * 32767), true));
  return buf;
}
