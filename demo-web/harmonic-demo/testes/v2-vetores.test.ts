// Testes do codec Elo v2 em TypeScript contra os vetores oficiais de spec/vetores/elo-v2.json.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { test } from 'node:test';
import {
  CODIGO_RESERVADO_FIM,
  CODIGO_RESERVADO_INICIO,
  EPOCA,
  MAX_MINUTO,
  N_SIMBOLOS,
  RAZOES,
  codificar,
  crc16,
  decodificar,
  lerRazao,
  proteger,
} from '../src/lib/elo/v2/index.ts';

type CasoIdaEVolta = {
  id: string;
  categoria: string;
  operacao: 'ida_e_volta';
  entrada: { razao: string; indice_razao: number; minuto_unix: number; passo: number };
  esperado: {
    valido: true;
    codigo_14_bits: number;
    delta_minuto: number;
    crc16_hex: string;
    simbolos: number[];
  };
};

type CasoCodificarRecusado = {
  id: string;
  categoria: string;
  operacao: 'codificar_recusado';
  entrada: { razao: string; minuto_unix: number; passo: number };
  esperado: { valido: false };
};

type CasoDecodificar = {
  id: string;
  categoria: string;
  operacao: 'decodificar';
  entrada: { simbolos: number[] };
  esperado:
    | { valido: true; razao: string; minuto_unix: number; passo: number; simbolos_corrigidos: number[] }
    | { valido: false; motivo_referencia: string };
};

type ArquivoVetores = {
  versao_formato: string;
  total_casos_simbolicos: number;
  parametros: {
    epoca_minuto_unix: number;
    codigo_reservado_inicio: number;
    codigo_reservado_fim: number;
    crc16_check_123456789: string;
  };
  casos: Array<CasoIdaEVolta | CasoCodificarRecusado | CasoDecodificar>;
};

const RAIZ = resolve(import.meta.dirname, '../../..');
const ARQUIVO_VETORES = join(RAIZ, 'spec/vetores/elo-v2.json');
const vetores: ArquivoVetores = JSON.parse(readFileSync(ARQUIVO_VETORES, 'utf8'));

test('parâmetros e CRC-16 de referência conferem com spec/vetores/elo-v2.json', () => {
  assert.equal(vetores.versao_formato, 'elo-v2');
  assert.ok(vetores.total_casos_simbolicos >= 60);
  assert.equal(vetores.casos.length, vetores.total_casos_simbolicos);
  assert.equal(RAZOES.length, 159);
  assert.equal(EPOCA, vetores.parametros.epoca_minuto_unix);
  assert.equal(CODIGO_RESERVADO_INICIO, vetores.parametros.codigo_reservado_inicio);
  assert.equal(CODIGO_RESERVADO_FIM, vetores.parametros.codigo_reservado_fim);

  const bitsCheck: number[] = [];
  for (const ch of '123456789') {
    const b = ch.charCodeAt(0);
    for (let i = 7; i >= 0; i--) bitsCheck.push((b >> i) & 1);
  }
  assert.equal(`0x${crc16(bitsCheck).toString(16).toUpperCase().padStart(4, '0')}`, vetores.parametros.crc16_check_123456789);
});

type Campos = { razao: string; minuto_unix: number; passo: number };
const mensagem = (c: Campos) => ({ razao: lerRazao(c.razao), minutoUnix: c.minuto_unix, passo: c.passo });

function conferirIdaEVolta(caso: CasoIdaEVolta) {
  const msg = mensagem(caso.entrada);
  const simbolos = codificar(msg);
  assert.deepEqual(simbolos, caso.esperado.simbolos, caso.id);
  assert.deepEqual(decodificar(simbolos), msg, caso.id);
}

function conferirDecodificar({ id, entrada, esperado }: CasoDecodificar) {
  if (esperado.valido) assert.deepEqual(decodificar(entrada.simbolos), mensagem(esperado), id);
  else assert.throws(() => decodificar(entrada.simbolos), Error, id);
}

function conferir(caso: ArquivoVetores['casos'][number]) {
  switch (caso.operacao) {
    case 'ida_e_volta':
      return conferirIdaEVolta(caso);
    case 'decodificar':
      return conferirDecodificar(caso);
    case 'codificar_recusado':
      return assert.throws(() => codificar(mensagem(caso.entrada)), Error, caso.id);
    default:
      return assert.fail('operação desconhecida no arquivo de vetores');
  }
}

test('todos os casos de spec/vetores/elo-v2.json passam no codec TypeScript', () => {
  vetores.casos.forEach(conferir);
});

test('corrige qualquer erro de 1 símbolo nas 15 posições e 15 máscaras', () => {
  const msg = { razao: { a: 9, b: 11 }, minutoUnix: 29_965_560, passo: 48 };
  const certo = codificar(msg);
  for (let pos = 0; pos < N_SIMBOLOS; pos++) {
    for (let mascara = 1; mascara < 16; mascara++) {
      const ruim = [...certo];
      ruim[pos] ^= mascara;
      assert.deepEqual(decodificar(ruim), msg, `pos=${pos} mascara=${mascara}`);
    }
  }
});

test('recusa entradas malformadas (comprimento != 15, símbolo fora de 0..15, endereço fora de H16)', () => {
  // Caso cuja paridade é [0, 0]: versão TS deve recusar lista truncada em 13 ou 14 símbolos.
  const paridadeZero = codificar({ razao: { a: 1, b: 16 }, minutoUnix: 29_934_760, passo: 0 });
  assert.deepEqual(paridadeZero.slice(13), [0, 0]);
  assert.throws(() => decodificar(paridadeZero.slice(0, 13)));
  assert.throws(() => decodificar(paridadeZero.slice(0, 14)));
  assert.throws(() => decodificar([...paridadeZero, 0]));
  assert.throws(() => decodificar([]));

  for (let i = 0; i < N_SIMBOLOS; i++) {
    const comAusente = [...paridadeZero];
    delete comAusente[i];
    assert.throws(() => decodificar(comAusente), Error, `posição ${i} ausente`);
  }
  assert.throws(() => proteger(new Array(13)));

  const foraFaixa = [...paridadeZero];
  foraFaixa[0] = 16;
  assert.throws(() => decodificar(foraFaixa));
  foraFaixa[0] = -1;
  assert.throws(() => decodificar(foraFaixa));
  foraFaixa[0] = 1.5;
  assert.throws(() => decodificar(foraFaixa));

  assert.throws(() => proteger(paridadeZero.slice(0, 12)));
  for (const ruim of ['', '1/2/3', '0/1', '-1/2', '1.5/2', ' 1/2', '1/']) assert.throws(() => lerRazao(ruim), Error, ruim);
  assert.throws(() => codificar({ razao: { a: 17, b: 16 }, minutoUnix: EPOCA, passo: 0 }));
  assert.throws(() => codificar({ razao: { a: 2, b: 4 }, minutoUnix: EPOCA, passo: 0 }));
  assert.throws(() => codificar({ razao: { a: 1, b: 1 }, minutoUnix: MAX_MINUTO + 1, passo: 0 }));
});
