import type { Quadro } from '@/lib/elo/receptor';
import type { NomeGrandeza, Sensor } from '@/lib/elo/formato';
import css from './latam.module.css';
import { LOCALE, nomePais, nomePorto, TEXTOS, type Idioma } from './textos';

export type Mensagem = { sensor: Sensor; valor: number; minutoUnix: number };

export function formatos(idioma: Idioma) {
  const t = TEXTOS[idioma];
  return {
    valor: (g: NomeGrandeza, v: number, casas = 0) =>
      `${v.toLocaleString(LOCALE[idioma], { maximumFractionDigits: casas, minimumFractionDigits: casas })} ${g === 'temperatura' ? '°C' : t.nos}`,
    hora: (minuto: number) => `${new Date(minuto * 60_000).toLocaleString(LOCALE[idioma], { timeZone: 'UTC', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false })} UTC`,
    hz: (v: number, casas = 1) => `${v.toLocaleString(LOCALE[idioma], { minimumFractionDigits: casas, maximumFractionDigits: casas })} Hz`,
  };
}

// Dados com CRC conferido têm hora confiável, mesmo quando o tom não confirma o valor.
function textoDoValor(idioma: Idioma, q: Quadro, s: Sensor): string | null {
  const t = TEXTOS[idioma], f = formatos(idioma);
  if (q.integral && q.dados) return f.valor(s.grandeza, q.dados.valor);
  const doTom = q.valorDoTom === null ? null : f.valor(s.grandeza, q.valorDoTom, 1);
  return q.motivo === 'valor' && q.dados ? `${doTom} (${t.doTom}); ${f.valor(s.grandeza, q.dados.valor)} (${t.dosDados})` : doTom;
}

function linhasRecebidas(idioma: Idioma, q: Quadro | null) {
  const t = TEXTOS[idioma], s = q?.sensorDoTom ?? null;
  return {
    pais: s && nomePais(idioma, s.pais), porto: s && nomePorto(idioma, s.porto), sensor: s && t[s.grandeza],
    valor: q && s && textoDoValor(idioma, q, s),
    horario: q?.dados ? formatos(idioma).hora(q.dados.minutoUnix) : null,
  };
}

function Estado({ idioma, q }: { idioma: Idioma; q: Quadro | null }) {
  const t = TEXTOS[idioma];
  if (!q) return <p className={css.estado} data-tipo="nada"><b>✕ {t.nada}</b> {t.nadaTexto}</p>;
  if (q.integral) return <p className={css.estado} data-tipo="integral"><b>✓ {t.integral}</b> {t.integralTexto}</p>;
  return <p className={css.estado} data-tipo="parcial"><b>! {t.parcial}</b> {t.motivo[q.motivo ?? 'crc']} {!q.sensorDoTom && t.parcialSem}</p>;
}

export default function Recepcao({ idioma, enviado, quadro }: { idioma: Idioma; enviado: Mensagem; quadro: Quadro | null }) {
  const t = TEXTOS[idioma], f = formatos(idioma), r = linhasRecebidas(idioma, quadro);
  const e = {
    pais: nomePais(idioma, enviado.sensor.pais), porto: nomePorto(idioma, enviado.sensor.porto), sensor: t[enviado.sensor.grandeza],
    valor: f.valor(enviado.sensor.grandeza, enviado.valor), horario: f.hora(enviado.minutoUnix),
  };
  return (
    <div className={css.recepcao}>
      <Estado idioma={idioma} q={quadro} />
      <table>
        <thead><tr><td /><th scope="col">{t.enviado}</th><th scope="col">{t.recebido}</th></tr></thead>
        <tbody>
          {(['pais', 'porto', 'sensor', 'valor', 'horario'] as const).map((c) => (
            <tr key={c}><th scope="row">{t[c]}</th><td>{e[c]}</td><td data-falta={!r[c] || undefined}>{r[c] ?? t.naoRecebido}</td></tr>
          ))}
          <tr><th scope="row">{t.crc}</th><td /><td data-falta={!quadro?.dados || undefined}>{quadro?.dados ? t.confere : t.naoConfere}</td></tr>
        </tbody>
      </table>
      <p className={css.nota}>{t.crcExplica}</p>
    </div>
  );
}
