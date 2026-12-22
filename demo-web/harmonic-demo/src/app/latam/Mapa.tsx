import { MAPA, OUTROS_PAISES, PAISES_DO_PLANO, projetar } from '@/lib/elo/mapa';
import css from './latam.module.css';
import { ESTACAO, nomePorto, TEXTOS, type Idioma } from './textos';

export type PontoDoMapa = { estacao: string; porto: string; temLeitura: boolean };

// Posição do nome em relação ao ponto, para vizinhos não se sobreporem.
const ROTULO: Record<string, [number, number, 'start' | 'end']> = {
  SUMU: [16, 18, 'start'], SABE: [-10, 26, 'end'], SCVM: [-14, 2, 'end'], SBNF: [16, 30, 'start'], SBST: [20, 22, 'start'],
  SBRJ: [20, 4, 'start'], SPJC: [-14, 6, 'end'], SEGU: [-14, 6, 'end'], SKCG: [-14, 10, 'end'], SKBQ: [6, -14, 'start'],
  MMZO: [-72, 30, 'start'], MMVR: [14, 6, 'start'],
};

export default function Mapa({ idioma, pontos, escolhida, escolher }: { idioma: Idioma; pontos: PontoDoMapa[]; escolhida: string; escolher: (e: string) => void }) {
  const t = TEXTOS[idioma];
  return (
    <figure className={css.mapa}>
      <svg viewBox={`0 0 ${MAPA.largura} ${MAPA.altura}`} role="group" aria-label={t.mapa}>
        <path d={OUTROS_PAISES} className={css.terraFora} />
        <path d={PAISES_DO_PLANO} className={css.terra} />
        {pontos.map((p) => {
          const { x, y } = projetar(ESTACAO[p.estacao].lat, ESTACAO[p.estacao].lon);
          const [dx, dy, lado] = ROTULO[p.estacao];
          const nome = nomePorto(idioma, p.porto);
          return (
            <g key={p.estacao} role="button" tabIndex={0} aria-pressed={p.estacao === escolhida}
              aria-label={`${nome}: ${p.temLeitura ? t.legendaCom : t.legendaSem}`} className={css.ponto}
              onClick={() => escolher(p.estacao)}
              onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); escolher(p.estacao); } }}>
              <text x={x + dx} y={y + dy} textAnchor={lado}>{nome}</text>
              <circle cx={x} cy={y} r={17} className={css.alvo} />
              <circle cx={x} cy={y} r={p.estacao === escolhida ? 9 : 6} className={p.temLeitura ? css.cheio : css.vazio} />
              {p.estacao === escolhida && <circle cx={x} cy={y} r={15} className={css.anel} />}
            </g>
          );
        })}
      </svg>
      <figcaption>
        <span><i className={css.amostraCheia} /> {t.legendaCom}</span>
        <span><i className={css.amostraVazia} /> {t.legendaSem}</span>
        <span>{t.notaMapa}</span>
      </figcaption>
    </figure>
  );
}
