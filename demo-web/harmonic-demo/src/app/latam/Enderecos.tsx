import { useState } from 'react';
import { escrever, F0, NOS, SENSORES, valorDe, type Fracao, type NomeGrandeza, type Sensor } from '@/lib/elo/formato';
import css from './latam.module.css';
import { LOCALE, nomePais, nomePorto, TEXTOS, type Idioma } from './textos';

const NO = new Map([...NOS.values()].map((n) => [escrever(n.meio), n]));
const agrupar = <T,>(lista: T[], chave: (x: T) => string) => [...new Set(lista.map(chave))].map((c) => lista.filter((x) => chave(x) === c));
const PAISES = agrupar(SENSORES, (s) => s.pais).map((sensores) => ({ sensores, portos: agrupar(sensores, (s) => s.estacao) }));

type Props = { idioma: Idioma; sensor: Sensor; comLeitura: Set<string>; escolher: (estacao: string, g?: NomeGrandeza) => void };

function useFaixa(idioma: Idioma) {
  const n = (hz: number) => hz.toLocaleString(LOCALE[idioma], { maximumFractionDigits: 0 });
  return (f: Fracao) => {
    const no = NO.get(escrever(f));
    if (!no) return '';
    return no.ate.b === 0 ? `> ${n(valorDe(no.de) * F0)} Hz` : `${n(valorDe(no.de) * F0)}–${n(valorDe(no.ate) * F0)} Hz`;
  };
}

export function Arvore({ idioma, sensor, comLeitura, escolher }: Props) {
  const t = TEXTOS[idioma], faixa = useFaixa(idioma);
  const [abertos, setAbertos] = useState<Record<string, boolean>>({});
  return (
    <ul className={css.arvore}>
      {PAISES.map(({ sensores: [p], portos }) => {
        const aberto = abertos[p.pais] ?? p.pais === sensor.pais;
        return (
          <li key={p.pais}>
            <button type="button" aria-expanded={aberto} onClick={() => setAbertos({ ...abertos, [p.pais]: !aberto })}>
              <b>{nomePais(idioma, p.pais)}</b><span>{escrever(p.razaoPais)}</span><span>{faixa(p.razaoPais)}</span>
            </button>
            {aberto && <ul>{portos.map((sensores) => {
              const porto = sensores[0], tem = comLeitura.has(porto.estacao);
              return (
                <li key={porto.estacao}>
                  <button type="button" aria-pressed={porto.estacao === sensor.estacao} onClick={() => escolher(porto.estacao)}>
                    <b>{nomePorto(idioma, porto.porto)}</b><span>{escrever(porto.razaoPorto)}</span><span>{faixa(porto.razaoPorto)}</span>
                    {!tem && <em>{t.legendaSem}</em>}
                  </button>
                  <ul>{sensores.map((s) => (
                    <li key={s.grandeza}>
                      <button type="button" aria-pressed={s === sensor} onClick={() => escolher(s.estacao, s.grandeza)}>
                        <b>{t[s.grandeza]}</b><span>{escrever(s.razao)}</span><span>{faixa(s.razao)}</span>
                      </button>
                    </li>
                  ))}</ul>
                </li>
              );
            })}</ul>}
          </li>
        );
      })}
    </ul>
  );
}

// Escala logarítmica: a mesma razão ocupa a mesma largura em qualquer ponto.
const GRAVE = 240, AGUDO = 12_000;
const posicao = (hz: number) => (Math.log(Math.max(hz, GRAVE) / GRAVE) / Math.log(AGUDO / GRAVE)) * 100;

export function Regua({ idioma, sensor, tomHz }: { idioma: Idioma; sensor: Sensor; tomHz: number | null }) {
  const t = TEXTOS[idioma];
  return (
    <figure className={css.regua}>
      <figcaption>{t.regua} (Hz)</figcaption>
      <div className={css.trilho} role="img" aria-label={t.regua}>
        {SENSORES.map((s) => {
          const x = posicao(valorDe(s.de) * F0), fim = posicao(valorDe(s.ate) * F0);
          return <i key={escrever(s.razao)} title={`${nomePorto(idioma, s.porto)}, ${t[s.grandeza]}`} data-atual={s === sensor || undefined} style={{ left: `${x}%`, width: `calc(${fim - x}% - 1px)` }} />;
        })}
        {tomHz !== null && <u style={{ left: `${posicao(tomHz)}%` }} />}
      </div>
      <div className={css.escala}>
        {[300, 600, 1200, 2400, 4800, 9600].map((hz) => <span key={hz} style={{ left: `${posicao(hz)}%` }}>{hz.toLocaleString(LOCALE[idioma])}</span>)}
      </div>
    </figure>
  );
}
