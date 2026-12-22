// O receptor do navegador e o do Python têm de entender os mesmos arquivos, nos dois sentidos.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { test } from 'node:test';
import { codificar, escrever, NOS, SENSORES, valorDe, valorParaRazao, type Sensor } from '../src/lib/elo/formato.ts';
import { receber } from '../src/lib/elo/receptor.ts';
import { comRuido, gravarWav, modular } from '../src/lib/elo/transmissor.ts';
import { validar, vigente, type Registro } from '../src/lib/elo/validacao.ts';

const RAIZ = resolve(import.meta.dirname, '../../..');
const AMOSTRA = join(RAIZ, 'nautam_elo/amostras/metar-2026-12-22.json');
const gravado: { lido_em: string; registros: Registro[] } = JSON.parse(readFileSync(AMOSTRA, 'utf8'));
const AGORA = Date.parse(gravado.lido_em) / 1000;
const ESTACOES = [...new Set(SENSORES.map((s) => s.estacao))];
const pasta = mkdtempSync(join(tmpdir(), 'elo-'));
const python = (...args: string[]) => execFileSync(process.env.PYTHON ?? 'python3', args, { cwd: RAIZ, encoding: 'utf8' });
const portoDe = (e: string) => SENSORES.find((s) => s.estacao === e) as Sensor;
const semente = (n: number) => () => { n = (n * 1664525 + 1013904223) % 2 ** 32; return n / 2 ** 32; };
const wavDe = (s: Sensor, v: number, snr: number | null = null, n = 1) => gravarWav(comRuido(modular({ sensor: s, minutoUnix: 29965560, valor: v }), snr, semente(n)));

test('plano de endereços idêntico ao do Python e 159 razões', () => {
  assert.deepEqual(JSON.parse(readFileSync(join(import.meta.dirname, '../src/lib/elo/portos.json'), 'utf8')),
    JSON.parse(readFileSync(join(RAIZ, 'nautam_elo/portos.json'), 'utf8')));
  assert.equal(NOS.size, 159);
  const py = JSON.parse(python('-c', `import json
from nautam_elo import formato as f
print(json.dumps([[s.estacao, s.grandeza.nome, str(s.razao), *s.faixa, f.valor_para_razao(s, 7), f.codificar(s.razao, 29965560, 7)] for s in f.carregar_plano()]))`));
  py.forEach(([est, g, razao, lo, hi, r, simbolos]: [string, string, string, number, number, number, number[]], i: number) => {
    const s = SENSORES[i];
    assert.deepEqual([s.estacao, s.grandeza, escrever(s.razao), codificar({ razao: s.razao, minutoUnix: 29965560, valor: 7 })], [est, g, razao, simbolos]);
    for (const [a, b] of [[valorDe(s.de), lo], [valorDe(s.ate), hi], [valorParaRazao(s, 7), r]]) assert.ok(Math.abs(a - b) < 1e-12);
  });
});

test('Python transmite, navegador recebe: 18 leituras reais', () => {
  const wav = join(pasta, 'py.wav');
  python('-m', 'nautam_elo.transmitir', wav, '--amostra', AMOSTRA);
  const doPython = JSON.parse(python('-m', 'nautam_elo.receber', wav));
  const bytes = readFileSync(wav);
  const quadros = receber(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) as ArrayBuffer);
  assert.equal(quadros.length, 18);
  quadros.forEach((q, i) => {
    const e = doPython.leituras[i];
    assert.ok(q.integral);
    assert.deepEqual([q.sensorDoTom?.estacao, q.sensorDoTom?.grandeza, q.dados?.valor], [e.estacao, e.grandeza, e.valor]);
    assert.equal(new Date((q.dados?.minutoUnix ?? 0) * 60_000).toISOString().slice(0, 16) + 'Z', e.observado_em);
    assert.ok(Math.abs((q.valorDoTom ?? 0) - e.valor_pelo_tom) < 0.02);
  });
});

test('navegador transmite, Python recebe: todos os 24 sensores', () => {
  for (const s of SENSORES) {
    const wav = join(pasta, 'ts.wav');
    writeFileSync(wav, new Uint8Array(wavDe(s, 13)));
    const [l, ...resto] = JSON.parse(python('-m', 'nautam_elo.receber', wav)).leituras;
    assert.deepEqual([l.estacao, l.grandeza, l.valor, resto.length], [s.estacao, s.grandeza, 13, 0]);
  }
});

test('ruído forte: informação parcial nunca é anunciada como verificada', () => {
  const s = portoDe('SBRJ');
  let parciais = 0;
  for (let n = 1; n <= 12; n++) {
    for (const q of receber(wavDe(s, 28, -20, n))) {
      if (q.integral) assert.deepEqual([q.sensorDoTom, q.dados?.valor], [s, 28]);
      else { assert.ok(q.motivo); parciais += Number(q.sensorDoTom === s); }
    }
  }
  assert.ok(parciais > 0);
});

test('silêncio, ruído puro e áudio cortado não viram leitura', () => {
  assert.deepEqual(receber(gravarWav(new Float64Array(48_000))), []);
  const sorteio = semente(5);
  assert.deepEqual(receber(gravarWav(new Float64Array(96_000).map(() => sorteio() * 0.2 - 0.1))), []);
  assert.deepEqual(receber(wavDe(portoDe('SBRJ'), 28).slice(0, 44 + 90_000)), []);
});

test('fonte: mesmas decisões do Python e boletim trocado recusado', () => {
  const s = validar(gravado.registros, ESTACOES, AGORA);
  assert.deepEqual(ESTACOES.filter((e) => !s[e].ok).sort(), ['MMVR', 'MMZO', 'SBST']);
  const rio = gravado.registros.find((r) => r.icaoId === 'SBRJ') as Registro;
  const recusa = (muda: Partial<Registro>) => { const x = validar([{ ...rio, ...muda }], ['SBRJ'], AGORA).SBRJ; return x.ok ? null : x.recusa; };
  assert.equal(recusa({}), null);
  assert.equal(recusa({ rawOb: rio.rawOb.replace('SBRJ', 'SPJC') }), 'estacao');
  assert.equal(recusa({ rawOb: rio.rawOb.replace('221000Z', '211000Z') }), 'horario');
  assert.equal(recusa({ temp: 12 }), 'campos');
  assert.equal(recusa({ wspd: 95, rawOb: rio.rawOb.replace('VRB02KT', '09095G120KT') }), 'faixa');
  assert.equal(recusa({ temp: undefined }), 'incompleta');
  assert.equal(recusa({ obsTime: rio.obsTime + 5400, rawOb: rio.rawOb.replace('221000Z', '221130Z') }), 'futura');
  assert.equal(recusa({ obsTime: rio.obsTime - 86400, rawOb: rio.rawOb.replace('221000Z', '211000Z') }), 'antiga');
  const ausente = validar([], ['SBRJ'], AGORA).SBRJ;
  assert.equal(ausente.ok || ausente.recusa, 'ausente');
});

test('fonte malformada: Python e navegador tomam a mesma decisão, e só a estação afetada cai', () => {
  const rio = gravado.registros.find((r) => r.icaoId === 'SBRJ') as Registro;
  const bs = gravado.registros.find((r) => r.icaoId === 'SABE') as Registro;
  const ruins: Record<string, unknown>[] = [
    { wspd: 2.9 }, { wspd: '2' }, { wspd: null }, { wspd: -2 }, { temp: 28.4 }, { temp: 28.6 }, { temp: '28' }, { temp: {} },
    { obsTime: 'xx' }, { obsTime: String(rio.obsTime) }, { obsTime: [1] }, { obsTime: null }, { obsTime: true }, { obsTime: 1e20 }, { obsTime: 1e15 },
    { obsTime: -1e15 }, { obsTime: rio.obsTime + 0.5 }, { obsTime: rio.obsTime + 60 }, { icaoId: null }, { icaoId: ['SBRJ'] }, { rawOb: null }, { rawOb: '' },
    { rawOb: rio.rawOb.replace('VRB02KT', '/////KT') }, { rawOb: rio.rawOb.replace('SBRJ', 'SPJC') }, { rawOb: rio.rawOb.replace('2210', '2110') },
  ];
  const casos = [[rio], ...ruins.flatMap((m) => [[{ ...rio, ...m }], [{ ...rio, ...m }, rio], [rio, { ...rio, ...m }]])].map((c) => [...c, bs]);
  const doPython = JSON.parse(execFileSync(process.env.PYTHON ?? 'python3', ['-c', `import json, sys
from nautam_elo import metar
print(json.dumps([metar.validar(c, ["SBRJ", "SABE"], ${AGORA})[0] for c in json.load(sys.stdin)]))`], { cwd: RAIZ, encoding: 'utf8', input: JSON.stringify(casos) }));
  let recusados = 0;
  casos.forEach((c, i) => {
    const s = validar(c as Registro[], ['SBRJ', 'SABE'], AGORA);
    const daqui = Object.fromEntries(Object.entries(s).flatMap(([e, x]) => (x.ok
      ? [[e, { minuto_unix: x.leitura.minutoUnix, temperatura: x.leitura.temperatura, vento: x.leitura.vento }]] : [])));
    assert.deepEqual(daqui, doPython[i], JSON.stringify(c[0]));
    assert.ok(s.SABE.ok);
    recusados += Number(!s.SBRJ.ok);
  });
  assert.ok(recusados > 25);
});

test('leitura vence com a página aberta', () => {
  const s = validar(gravado.registros, ['SBRJ', 'SBST'], AGORA);
  const observado = 29965560 * 60;
  assert.ok(vigente(s.SBRJ, observado + 7200).ok);
  assert.deepEqual(vigente(s.SBRJ, observado + 7201), { ok: false, recusa: 'antiga', minutoUnix: 29965560 });
  assert.deepEqual(vigente(s.SBST, AGORA), s.SBST);
});

test('virada de ano: 23:50 de 31/12 lido em 01/01', () => {
  const obsTime = Date.UTC(2026, 11, 31, 23, 50) / 1000;
  const r = { icaoId: 'SBRJ', obsTime, temp: 28, wspd: 2, rawOb: 'METAR SBRJ 312350Z VRB02KT CAVOK 28/26 Q1011' };
  assert.ok(validar([r], ['SBRJ'], obsTime + 1200).SBRJ.ok);
  assert.ok(!validar([{ ...r, rawOb: r.rawOb.replace('312350', '012350') }], ['SBRJ'], obsTime + 1200).SBRJ.ok);
});
