'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import { escrever, F0, SENSORES, valorDe, valorParaRazao, type NomeGrandeza, type Sensor } from '@/lib/elo/formato';
import { receber, type Quadro } from '@/lib/elo/receptor';
import { comRuido, gravarWav, modular, type Mensagem } from '@/lib/elo/transmissor';
import { vigente, type Situacao } from '@/lib/elo/validacao';
import { Arvore, Regua } from './Enderecos';
import Espectro from './Espectro';
import css from './latam.module.css';
import Mapa from './Mapa';
import Recepcao, { formatos } from './Recepcao';
import { ESTACAO, nomePais, nomePorto, TEXTOS, type Idioma } from './textos';

const RUIDOS = ['-14', '-20', '-24'] as const;
const PORTOS = SENSORES.filter((s) => s.grandeza === 'temperatura');
const sensorDe = (estacao: string, g: NomeGrandeza) => SENSORES.find((s) => s.estacao === estacao && s.grandeza === g) as Sensor;

type Portos = Record<string, Situacao> | null;
type Envio = { mensagem: Mensagem; wav: ArrayBuffer; url: string; quadro: Quadro | null };

// Hora do servidor mais o tempo passado desde que a página abriu: não depende de o
// relógio do aparelho estar certo e continua valendo depois de a tela dormir.
function useRelogio(inicialMs: number): [number, () => number] {
  const [agora, setAgora] = useState(inicialMs);
  const aberto = useRef<number | null>(null);
  const conferir = useCallback(() => {
    aberto.current ??= Date.now();
    const atual = inicialMs + Math.max(0, Date.now() - aberto.current);
    setAgora(atual);
    return atual;
  }, [inicialMs]);
  useEffect(() => {
    conferir();
    const id = setInterval(conferir, 30_000);
    document.addEventListener('visibilitychange', conferir);
    return () => { clearInterval(id); document.removeEventListener('visibilitychange', conferir); };
  }, [conferir]);
  return [agora, conferir];
}

function primeira(portos: Portos): string {
  return ['SBST', 'SBRJ', ...PORTOS.map((p) => p.estacao)].find((e) => portos?.[e]?.ok) ?? 'SBST';
}

// O receptor ganha só os bytes do arquivo de áudio.
function enviar(mensagem: Mensagem, snr: number | null): Envio {
  const wav = gravarWav(comRuido(modular(mensagem), snr));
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
        <p className={css.alerta}><b>{t.semLeitura}.</b> {situacao ? t.recusa[situacao.recusa] : ''} {minuto ? `${t.ultima}: ${f.hora(minuto)}.` : ''}{' '}
          <button type="button" className={css.recarregar} onClick={() => window.location.reload()}>{t.recarregar}</button></p>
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

function Resultado({ idioma, envio }: { idioma: Idioma; envio: Envio }) {
  const t = TEXTOS[idioma], { sensor } = envio.mensagem;
  const audio = useRef<HTMLAudioElement>(null);
  useEffect(() => {
    if (audio.current) { audio.current.volume = 0.4; audio.current.play().catch(() => {}); }
    return () => URL.revokeObjectURL(envio.url);
  }, [envio]);
  return (
    <>
      <Recepcao idioma={idioma} enviado={envio.mensagem} quadro={envio.quadro} />
      <Espectro wav={envio.wav} sensor={sensor} titulo={t.espectro} partes={t.partes} audio={audio} />
      <audio ref={audio} src={envio.url} controls aria-label={t.audio} className={css.audio} />
      <a className={css.baixar} href={envio.url} download={`nautam-${sensor.estacao}-${sensor.grandeza}.wav`}>{t.baixar}</a>
    </>
  );
}

// Trocar de porto ou de sensor remonta este bloco (key) e apaga o resultado anterior.
function Transmissao({ idioma, mensagem, aindaVale }: { idioma: Idioma; mensagem: Mensagem; aindaVale: () => boolean }) {
  const t = TEXTOS[idioma];
  const [ruido, setRuido] = useState('');
  const [envio, setEnvio] = useState<Envio | null>(null);
  return (
    <>
      <div className={css.envio}>
        <label>{t.ruido}
          <select value={ruido} onChange={(e) => { setRuido(e.target.value); setEnvio(null); }}>
            <option value="">{t.semRuido}</option>
            {RUIDOS.map((r) => <option key={r} value={r}>{t.ruidoForte[r]}</option>)}
          </select>
        </label>
        <button type="button" onClick={() => { if (aindaVale()) setEnvio(enviar(mensagem, ruido ? Number(ruido) : null)); }}>{t.transmitir}</button>
        <p className={css.nota}>{t.notaRuido} {t.volume}</p>
      </div>
      <div aria-live="polite">{envio && <Resultado idioma={idioma} envio={envio} />}</div>
    </>
  );
}

const mensagemDe = (sensor: Sensor, situacao: Situacao | undefined): Mensagem | null =>
  situacao?.ok ? { sensor, valor: situacao.leitura[sensor.grandeza], minutoUnix: situacao.leitura.minutoUnix } : null;

export default function Painel({ idioma, portos: recebidos, agoraMs }: { idioma: Idioma; portos: Portos; agoraMs: number }) {
  const t = TEXTOS[idioma];
  const [agora, conferirHora] = useRelogio(agoraMs);
  const portos = recebidos && Object.fromEntries(Object.entries(recebidos).map(([e, s]) => [e, vigente(s, agora / 1000)]));
  const [sensor, setSensor] = useState(() => sensorDe(primeira(portos), 'temperatura'));
  const situacao = portos?.[sensor.estacao];
  const mensagem = mensagemDe(sensor, situacao);
  const tomHz = mensagem && F0 * valorParaRazao(sensor, mensagem.valor);
  const comLeitura = new Set(PORTOS.map((p) => p.estacao).filter((e) => portos?.[e]?.ok));
  const escolher = (estacao: string, g: NomeGrandeza = sensor.grandeza) => setSensor(sensorDe(estacao, g));

  return (
    <>
      <div className={css.mesa}>
        <div>
          <p className={css.contagem}>{t.comLeitura(comLeitura.size)}</p>
          <Mapa idioma={idioma} escolhida={sensor.estacao} escolher={escolher}
            pontos={PORTOS.map((p) => ({ estacao: p.estacao, porto: p.porto, temLeitura: comLeitura.has(p.estacao) }))} />
        </div>
        <div className={css.lado}>
          <Leitura idioma={idioma} sensor={sensor} situacao={situacao} agoraMs={agora} escolher={(g) => escolher(sensor.estacao, g)} />
          {mensagem && <Transmissao key={escrever(sensor.razao)} idioma={idioma} mensagem={mensagem}
            aindaVale={() => !!situacao && vigente(situacao, conferirHora() / 1000).ok} />}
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
