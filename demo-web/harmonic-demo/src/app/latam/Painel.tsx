'use client';

import { useEffect, useRef, useState } from 'react';
import { escrever, F0, SENSORES, valorDe, valorParaRazao, type NomeGrandeza, type Sensor } from '@/lib/elo/formato';
import { receber, type Quadro } from '@/lib/elo/receptor';
import { comRuido, gravarWav, modular } from '@/lib/elo/transmissor';
import type { Situacao } from '@/lib/elo/validacao';
import { Arvore, Regua } from './Enderecos';
import Espectro from './Espectro';
import css from './latam.module.css';
import Mapa from './Mapa';
import Recepcao, { formatos, type Mensagem } from './Recepcao';
import { ESTACAO, nomePais, nomePorto, TEXTOS, type Idioma } from './textos';

const RUIDOS = ['-14', '-20', '-24'] as const;
const PORTOS = SENSORES.filter((s) => s.grandeza === 'temperatura');
const sensorDe = (estacao: string, g: NomeGrandeza) => SENSORES.find((s) => s.estacao === estacao && s.grandeza === g) as Sensor;

type Portos = Record<string, Situacao> | null;
type Envio = { mensagem: Mensagem; wav: ArrayBuffer; url: string; quadro: Quadro | null };

function primeira(portos: Portos): string {
  return ['SBST', 'SBRJ', ...PORTOS.map((p) => p.estacao)].find((e) => portos?.[e]?.ok) ?? 'SBST';
}

// O receptor ganha só os bytes do arquivo de áudio.
function enviar(mensagem: Mensagem, snr: number | null): Envio {
  const wav = gravarWav(comRuido(modular(mensagem.sensor, mensagem.minutoUnix, mensagem.valor), snr));
  return { mensagem, wav, url: URL.createObjectURL(new Blob([wav], { type: 'audio/wav' })), quadro: receber(wav)[0] ?? null };
}

type LeituraProps = { idioma: Idioma; sensor: Sensor; situacao: Situacao | undefined; agoraMs: number; escolher: (g: NomeGrandeza) => void };

function Leitura({ idioma, sensor, situacao, agoraMs, escolher }: LeituraProps) {
  const t = TEXTOS[idioma], f = formatos(idioma);
  const minuto = situacao?.ok ? situacao.leitura.minutoUnix : situacao?.minutoUnix;
  return (
    <div className={css.leitura}>
      <h2>{nomePorto(idioma, sensor.porto)}, {nomePais(idioma, sensor.pais)}</h2>
      <p>{t.estacao}: {ESTACAO[sensor.estacao].nome} ({sensor.estacao})</p>
      {situacao?.ok ? (
        <>
          <div className={css.valores}>
            {(['temperatura', 'vento'] as const).map((g) => (
              <button key={g} type="button" aria-pressed={g === sensor.grandeza} onClick={() => escolher(g)}>
                <span>{t[g]}</span><strong>{f.valor(g, situacao.leitura[g])}</strong>
              </button>
            ))}
          </div>
          <p>{t.observado} {f.hora(situacao.leitura.minutoUnix)}, {t.idade(Math.max(0, Math.round(agoraMs / 60_000 - situacao.leitura.minutoUnix)))}</p>
          <p className={css.boletim}><span>{t.boletim}</span> {situacao.leitura.boletim}</p>
        </>
      ) : (
        <p className={css.alerta}><b>{t.semLeitura}.</b> {situacao ? t.recusa[situacao.recusa] : ''} {minuto ? `${t.ultima}: ${f.hora(minuto)}.` : ''}</p>
      )}
    </div>
  );
}

function Frequencias({ idioma, sensor, tomHz }: { idioma: Idioma; sensor: Sensor; tomHz: number | null }) {
  const t = TEXTOS[idioma], f = formatos(idioma);
  return (
    <section className={css.frequencias}>
      <h2>{t.frequencias}</h2>
      <p>{t.freqTexto}</p>
      <dl>
        <div><dt>{t.fundamental}</dt><dd>{f.hz(F0, 0)}</dd></div>
        <div><dt>{t.razaoSensor}</dt><dd>{escrever(sensor.razao)}</dd></div>
        <div><dt>{t.intervalo}</dt><dd>{escrever(sensor.de)} – {escrever(sensor.ate)}<br />{f.hz(valorDe(sensor.de) * F0)} – {f.hz(valorDe(sensor.ate) * F0)}</dd></div>
        <div><dt>{t.transmitida}</dt><dd>{tomHz === null ? t.semLeitura : f.hz(tomHz, 2)}</dd></div>
      </dl>
      <p className={css.nota}>{t.continua}</p>
      <Regua idioma={idioma} sensor={sensor} tomHz={tomHz} />
    </section>
  );
}

export default function Painel({ idioma, portos, agoraMs }: { idioma: Idioma; portos: Portos; agoraMs: number }) {
  const t = TEXTOS[idioma];
  const [estacao, setEstacao] = useState(() => primeira(portos));
  const [grandeza, setGrandeza] = useState<NomeGrandeza>('temperatura');
  const [ruido, setRuido] = useState('');
  const [envio, setEnvio] = useState<Envio | null>(null);
  const audio = useRef<HTMLAudioElement>(null);

  const sensor = sensorDe(estacao, grandeza);
  const situacao = portos?.[estacao];
  const valor = situacao?.ok ? situacao.leitura[grandeza] : null;
  const tomHz = valor === null ? null : F0 * valorParaRazao(sensor, valor);
  const comLeitura = new Set(PORTOS.map((p) => p.estacao).filter((e) => portos?.[e]?.ok));

  useEffect(() => {
    if (!envio) return;
    if (audio.current) { audio.current.volume = 0.4; audio.current.play().catch(() => {}); }
    return () => URL.revokeObjectURL(envio.url);
  }, [envio]);

  // Trocar de porto ou de sensor apaga o resultado: ele não valeria para a nova escolha.
  const escolher = (e: string, g: NomeGrandeza = grandeza) => { setEstacao(e); setGrandeza(g); setEnvio(null); };
  const transmitir = () => {
    if (situacao?.ok && valor !== null) setEnvio(enviar({ sensor, valor, minutoUnix: situacao.leitura.minutoUnix }, ruido ? Number(ruido) : null));
  };

  return (
    <>
      <div className={css.mesa}>
        <div>
          <p className={css.contagem}>{t.comLeitura(comLeitura.size)}</p>
          <Mapa idioma={idioma} escolhida={estacao} escolher={escolher}
            pontos={PORTOS.map((p) => ({ estacao: p.estacao, porto: p.porto, temLeitura: comLeitura.has(p.estacao) }))} />
        </div>
        <div className={css.lado}>
          <Leitura idioma={idioma} sensor={sensor} situacao={situacao} agoraMs={agoraMs} escolher={(g) => escolher(estacao, g)} />
          {valor !== null && (
            <div className={css.envio}>
              <label>{t.ruido}
                <select value={ruido} onChange={(e) => { setRuido(e.target.value); setEnvio(null); }}>
                  <option value="">{t.semRuido}</option>
                  {RUIDOS.map((r) => <option key={r} value={r}>{t.ruidoForte[r]}</option>)}
                </select>
              </label>
              <button type="button" onClick={transmitir}>{t.transmitir}</button>
              <p className={css.nota}>{t.notaRuido} {t.volume}</p>
            </div>
          )}
          <div aria-live="polite">
            {envio && (
              <>
                <Recepcao idioma={idioma} enviado={envio.mensagem} quadro={envio.quadro} />
                <Espectro wav={envio.wav} sensor={envio.mensagem.sensor} titulo={t.espectro} partes={t.partes} audio={audio} />
                <audio ref={audio} src={envio.url} controls aria-label={t.audio} className={css.audio} />
                <a className={css.baixar} href={envio.url} download={`nautam-${estacao}-${grandeza}.wav`}>{t.baixar}</a>
              </>
            )}
          </div>
        </div>
      </div>
      <div className={css.dupla}>
        <Frequencias idioma={idioma} sensor={sensor} tomHz={tomHz} />
        <section>
          <h2>{t.arvore}</h2>
          <p>{t.arvoreTexto}</p>
          <Arvore idioma={idioma} sensor={sensor} comLeitura={comLeitura} escolher={escolher} />
        </section>
      </div>
    </>
  );
}
