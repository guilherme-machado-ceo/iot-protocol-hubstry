import { useEffect, useRef, type RefObject } from 'react';
import { espectro } from '@/lib/elo/fft';
import { DUR, F0, N_SIMBOLOS, TAXA, valorDe, type Sensor } from '@/lib/elo/formato';
import { lerWav } from '@/lib/elo/receptor';
import css from './latam.module.css';

const TOPO_HZ = 12_500;
const JANELA = 2048, PASSO = 256;
const CLARO = [238, 245, 248], ESCURO = [11, 45, 64]; // uma só cor, do claro ao escuro

function desenhar(tela: HTMLCanvasElement, wav: ArrayBuffer) {
  const audio = lerWav(wav);
  const colunas = Math.floor((audio.length - JANELA) / PASSO), linhas = Math.floor((TOPO_HZ * JANELA) / TAXA);
  const quadros = Array.from({ length: colunas }, (_, c) => espectro(audio.subarray(c * PASSO, c * PASSO + JANELA), JANELA));
  const maximo = quadros.reduce((m, q) => q.reduce((a, b) => Math.max(a, b), m), 1e-9);
  tela.width = colunas; tela.height = linhas;
  const ctx = tela.getContext('2d');
  if (!ctx) return;
  const img = ctx.createImageData(colunas, linhas);
  for (let x = 0; x < colunas; x++) for (let y = 0; y < linhas; y++) {
    const db = 20 * Math.log10(quadros[x][linhas - 1 - y] / maximo + 1e-9);
    const k = Math.min(1, Math.max(0, 1 + db / 42)), i = (y * colunas + x) * 4;
    CLARO.forEach((c, j) => { img.data[i + j] = c + (ESCURO[j] - c) * k; });
    img.data[i + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
}

type Props = { wav: ArrayBuffer; sensor: Sensor; titulo: string; partes: string[]; audio: RefObject<HTMLAudioElement | null> };

export default function Espectro({ wav, sensor, titulo, partes, audio }: Props) {
  const tela = useRef<HTMLCanvasElement>(null), agulha = useRef<HTMLDivElement>(null);
  useEffect(() => { if (tela.current) desenhar(tela.current, wav); }, [wav]);
  useEffect(() => {
    let id = 0;
    const mover = () => {
      const a = audio.current;
      if (a && agulha.current) agulha.current.style.left = `${a.duration ? (a.currentTime / a.duration) * 100 : 0}%`;
      id = requestAnimationFrame(mover);
    };
    id = requestAnimationFrame(mover);
    return () => cancelAnimationFrame(id);
  }, [audio]);

  const total = (wav.byteLength - 44) / 2 / TAXA, inicio = 0.06;
  const larguras = [inicio + DUR.varredura + DUR.pausa, DUR.piloto, DUR.valor, N_SIMBOLOS * DUR.simbolo + inicio];
  const topo = (hz: number) => `${100 - (hz / TOPO_HZ) * 100}%`;
  const lo = valorDe(sensor.de) * F0, hi = valorDe(sensor.ate) * F0;
  return (
    <figure className={css.espectro}>
      <figcaption>{titulo}</figcaption>
      <div className={css.quadroEspectro}>
        <canvas ref={tela} role="img" aria-label={titulo} />
        {[0, 4000, 8000, 12000].map((hz) => <span key={hz} className={css.hz} style={{ top: topo(hz) }}>{hz / 1000} kHz</span>)}
        <div className={css.intervalo} style={{
          left: `${((larguras[0] + larguras[1]) / total) * 100}%`, width: `${(DUR.valor / total) * 100}%`, top: `calc(${topo(hi)} - 4px)`, height: `calc(${((hi - lo) / TOPO_HZ) * 100}% + 8px)`,
        }} />
        <div ref={agulha} className={css.agulha} />
      </div>
      <ol className={css.partes} style={{ gridTemplateColumns: larguras.map((l) => `minmax(0, ${l}fr)`).join(' ') }}>
        {partes.map((p) => <li key={p}>{p}</li>)}
      </ol>
    </figure>
  );
}
