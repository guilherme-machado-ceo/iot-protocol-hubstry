// Porte de nautam_elo/metar.py: só passa observação real, recente e coerente com o boletim.
export type Registro = { icaoId: string; obsTime: number; temp: number; wspd: number; rawOb: string };
export type Leitura = { minutoUnix: number; temperatura: number; vento: number; boletim: string };
export type Recusa = 'ausente' | 'antiga' | 'futura' | 'incompleta' | 'estacao' | 'horario' | 'campos' | 'faixa';
export type Situacao = { ok: true; leitura: Leitura } | { ok: false; recusa: Recusa; minutoUnix: number | null };

const IDADE_MAXIMA_S = 2 * 3600;
const FUTURO_MAXIMO_S = 600;

function doBoletim(texto: string): { temperatura: number; vento: number } | null {
  const corpo = texto.split(' RMK')[0];
  const vento = /\s(?:\d{3}|VRB)(\d{2,3})(?:G\d{2,3})?KT\b/.exec(corpo);
  const temp = /\s(M?)(\d{2})\/(?:M?\d{2})?(?=\s|$|=)/.exec(corpo);
  return vento && temp ? { temperatura: Number(temp[2]) * (temp[1] ? -1 : 1), vento: Number(vento[1]) } : null;
}

function origem(r: Registro): Recusa | null {
  const cab = /^(?:(?:METAR|SPECI)\s+)?(?:COR\s+)?([A-Z][A-Z0-9]{3})\s+(\d{6})Z\s/.exec(r.rawOb);
  if (!cab) return 'incompleta';
  if (cab[1] !== r.icaoId) return 'estacao';
  // AAAA-MM-DDTHH:MM em UTC vira DDHHMM; a data completa resolve virada de mês e de ano.
  const esperado = new Date(r.obsTime * 1000).toISOString().slice(8, 16).replace(/[T:]/g, '');
  return cab[2] === esperado ? null : 'horario';
}

function idade(r: Registro, agoraS: number): Recusa | null {
  const s = agoraS - r.obsTime;
  if (s < -FUTURO_MAXIMO_S) return 'futura';
  return s > IDADE_MAXIMA_S ? 'antiga' : null;
}

// Mesmas faixas do plano: -20 a 60 °C e 0 a 80 nós. Acima disso não cabe no intervalo do sensor.
const foraDaFaixa = (v: { temperatura: number; vento: number }) => v.temperatura < -20 || v.temperatura > 60 || v.vento > 80;

const completo = (r: Registro) => [r.obsTime, r.temp, r.wspd].every((x) => typeof x === 'number' && Number.isFinite(x)) && typeof r.rawOb === 'string';

function examinar(r: Registro | undefined, agoraS: number): Situacao {
  if (!r) return { ok: false, recusa: 'ausente', minutoUnix: null };
  if (!completo(r)) return { ok: false, recusa: 'incompleta', minutoUnix: null };
  const minutoUnix = Math.floor(r.obsTime / 60);
  const lido = doBoletim(r.rawOb);
  const recusa = origem(r) ?? idade(r, agoraS) ?? (lido ? null : 'incompleta');
  if (recusa || !lido) return { ok: false, recusa: recusa ?? 'incompleta', minutoUnix };
  if (Math.abs(r.temp - lido.temperatura) > 0.51 || r.wspd !== lido.vento) return { ok: false, recusa: 'campos', minutoUnix };
  if (foraDaFaixa(lido)) return { ok: false, recusa: 'faixa', minutoUnix };
  return { ok: true, leitura: { minutoUnix, ...lido, boletim: r.rawOb } };
}

// Só o registro mais recente de cada estação conta, mesmo que seja o recusado.
export function validar(registros: Registro[], estacoes: string[], agoraS: number): Record<string, Situacao> {
  const recentes = new Map<string, Registro>();
  for (const r of registros) if (!((recentes.get(r.icaoId)?.obsTime ?? -Infinity) > r.obsTime)) recentes.set(r.icaoId, r);
  return Object.fromEntries(estacoes.map((e) => [e, examinar(recentes.get(e), agoraS)]));
}
