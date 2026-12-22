// Quadro digital HPM-D48 (48 kHz, 480 amostras, f0 = 6 kHz), mesmo perfil de server/src/live/protocolo.ts.
// Cada leitura vira a amplitude de um canal; o receptor recupera o valor a partir do sinal somado.
// Canal emulado em software: sem rádio e, aqui, sem ruído.
import type { Leitura } from './fontes';

const F0 = 6000, TAXA = 48000, N = 480;
const RAZOES: [number, number][] = [[1, 1], [2, 1], [3, 2], [4, 3], [5, 4], [3, 1], [5, 3], [7, 4], [7, 5], [8, 5], [5, 2], [7, 3]];
const ESCALA = 10 ** (-1 / 20) / RAZOES.length; // não satura nem com os 12 canais no máximo

export type Canal = Leitura & { canal: number; razao: string; frequenciaHz: number; amplitude: number; recuperado: number; erro: number; saturada: boolean };

export function transmitir(leituras: Leitura[]): { canais: Canal[]; sinal: number[] } {
  const usados = leituras.slice(0, RAZOES.length).map((l, i) => {
    const [a, b] = RAZOES[i];
    return { l, i, a, b, amplitude: 0.1 + 0.9 * Math.min(1, Math.max(0, l.valor / l.maximo)), fase: (-Math.PI * i * (i + 1)) / RAZOES.length };
  });
  const sinal = Array.from({ length: N }, (_, n) => {
    const s = usados.reduce((x, u) => x + u.amplitude * Math.sin((2 * Math.PI * (u.a / u.b) * F0 * n) / TAXA + u.fase), 0);
    return Math.round(s * ESCALA * 32767) / 32767; // PCM de 16 bits
  });
  const canais = usados.map(({ l, i, a, b, amplitude }) => {
    const w = (2 * Math.PI * (a / b) * F0) / TAXA;
    let re = 0, im = 0;
    sinal.forEach((v, n) => { re += v * Math.cos(w * n); im += v * Math.sin(w * n); });
    const recebida = (2 * Math.hypot(re, im)) / N / ESCALA;
    const recuperado = Math.min(1, Math.max(0, (recebida - 0.1) / 0.9)) * l.maximo;
    return { ...l, canal: i + 1, razao: `${a}/${b}`, frequenciaHz: (a / b) * F0, amplitude, recuperado,
      erro: Math.abs(recuperado - l.valor), saturada: l.valor > l.maximo };
  });
  return { canais, sinal };
}
