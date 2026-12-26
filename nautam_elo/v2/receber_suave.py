"""Receptor suave da versão 2: o mesmo quadro, com mais informação tirada do mesmo áudio.

    python3 -m nautam_elo.v2.receber_suave sinal.wav [--agora 2026-12-22T10:30Z]

Primeiro lê o quadro exatamente como o receptor atual (v2/receber.py). Se a
mensagem não passar, tenta de novo com três recursos, sem mudar o que é transmitido:

1. relógio medido no quadro inteiro (piloto e 15 símbolos), e não só no piloto;
2. desconto do eco: a energia que sobrou do símbolo anterior em cada tom;
3. confiança de cada símbolo: os menos confiáveis são trocados pela segunda
   opção, ou tratados como apagados, e o código Reed-Solomon refaz a conta.

Cada tentativa extra é mais uma chance de aceitar mensagem errada, porque só o
CRC-16 (código de verificação de erro, de 16 bits) confere. Por isso as
tentativas extras são poucas (19 por quadro) e só valem com endereço do plano e
minuto plausível: perto da hora do relógio de quem recebe (`JANELA_MIN`). Sem
`--agora` este receptor lê o mesmo que o atual. O aceite indevido medido está em
canais/resultado-aceite.json; os parâmetros foram escolhidos em salas, ruídos e
sementes de ajuste, separados dos de avaliação (canais/escada.py).
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from itertools import combinations
from typing import Dict, List, NamedTuple, Optional, Tuple

import numpy as np

from nautam_elo import formato as v1
from nautam_elo.receber import ler_wav
from nautam_elo.v2 import formato as fm
from nautam_elo.v2 import modem
from nautam_elo.v2.receber import interpretar

TROCAS = 4                    # símbolos menos confiáveis que podem ir para a segunda opção
APAGAVEIS = 3                 # símbolos menos confiáveis que podem ser apagados, dois a dois
JANELA_MIN = (-180, 10)       # minuto da leitura aceito, em relação ao relógio de quem recebe
PASSO_RELOGIO = 4e-4          # grade de busca do relógio: 0,04%
ALCANCE_RELOGIO = 8           # passos para cada lado do relógio que a varredura indicou
ECO_MAXIMO = 0.9              # fração da energia de um símbolo que pode sobrar no seguinte

# Combinações dos menos confiáveis, das mais prováveis para as menos: 16 trocas e 3 pares apagados.
_TROCAS = [c for n in range(TROCAS + 1) for c in combinations(range(TROCAS), n)]
_APAGADOS = list(combinations(range(APAGAVEIS), 2))
TENTATIVAS = len(_TROCAS) + len(_APAGADOS)
PILOTO = int(np.argmin(np.abs(modem.ALFABETO - 1)))      # o tom do alfabeto que é o próprio piloto

# --- Aritmética de GF(16), o corpo finito de 16 elementos do código Reed-Solomon, em tabelas,
#     para conferir muitas sequências de uma vez -----------------------------------------

_EXP = np.array(fm._EXP, dtype=np.int64)
_LOG = np.zeros(16, dtype=np.int64)
_LOG[_EXP] = np.arange(15)
_VEZES = np.array([[fm._vezes(a, b) for b in range(16)] for a in range(16)], dtype=np.int64)
_CRC4 = np.array([v1.crc16([0] * 16 + fm._bits(n, 4)) ^ v1.crc16([0] * 20) for n in range(16)], dtype=np.int64)
_CRC_INICIAL = 0xFFFF


class Opcoes(NamedTuple):
    """Uma linha por quadro: as duas melhores opções de cada símbolo e a ordem de confiança."""
    primeira: np.ndarray
    segunda: np.ndarray
    ordem: np.ndarray                                    # posições, da menos para a mais confiável


class Escuta(NamedTuple):
    """O que quem recebe sabe antes de ouvir."""
    perfil: fm.Perfil
    sensores: List[v1.Sensor]
    agora: Optional[int]                                 # minuto Unix do relógio, se houver


def corrigir(palavras: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Reed-Solomon (15, 13): desfaz até 1 símbolo errado em cada linha. Devolve (palavras, resolvidas)."""
    palavras = palavras.copy()
    s0 = np.bitwise_xor.reduce(palavras, axis=1)
    s1 = np.bitwise_xor.reduce(_VEZES[palavras, _EXP], axis=1)
    um_erro = (s0 != 0) & (s1 != 0)
    linhas = np.flatnonzero(um_erro)
    onde = (_LOG[s1[linhas]] - _LOG[s0[linhas]]) % 15
    palavras[linhas, onde] ^= s0[linhas]
    return palavras, um_erro | ((s0 == 0) & (s1 == 0))


def apagar(palavras: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Refaz os símbolos das posições `a` e `b` de cada linha a partir dos outros 13."""
    palavras = palavras.copy()
    linhas = np.arange(len(palavras))
    palavras[linhas, a] = palavras[linhas, b] = 0
    s0 = np.bitwise_xor.reduce(palavras, axis=1)
    s1 = np.bitwise_xor.reduce(_VEZES[palavras, _EXP], axis=1)
    # x + y = s0  e  x.A + y.B = s1, com A e B os pesos das duas posições
    pa, pb = _EXP[a], _EXP[b]
    y = _VEZES[s1 ^ _VEZES[pa, s0], _EXP[-_LOG[pa ^ pb] % 15]]
    palavras[linhas, a], palavras[linhas, b] = s0 ^ y, y
    return palavras


def conferir(palavras: np.ndarray, validos: np.ndarray, agora: Optional[int]) -> np.ndarray:
    """Quais linhas têm CRC certo, endereço do plano e, se `agora` for dado, minuto plausível."""
    crc = np.full(len(palavras), _CRC_INICIAL, dtype=np.int64)
    for k in range(9):                                   # 36 bits de corpo
        crc = ((crc << 4) & 0xFFFF) ^ _CRC4[(crc >> 12) ^ palavras[:, k]]
    recebido = (palavras[:, 9] << 12) | (palavras[:, 10] << 8) | (palavras[:, 11] << 4) | palavras[:, 12]
    p = palavras
    endereco = (p[:, 0] << 10) | (p[:, 1] << 6) | (p[:, 2] << 2) | (p[:, 3] >> 2)
    boas = (crc == recebido) & validos[endereco]
    if agora is not None:
        minuto = ((p[:, 3] & 3) << 20) | (p[:, 4] << 16) | (p[:, 5] << 12) | (p[:, 6] << 8) | (p[:, 7] << 4) | p[:, 8]
        atraso = minuto + fm.EPOCA - agora
        boas &= (atraso >= JANELA_MIN[0]) & (atraso <= JANELA_MIN[1])
    return boas


def enderecos_validos(sensores: List[v1.Sensor]) -> np.ndarray:
    """Para cada um dos 16.384 valores do campo de endereço e valor: é de um sensor do plano?"""
    do_plano = {fm.RAZOES.index(s.razao) for s in sensores}
    return np.array([n // fm.VALORES in do_plano for n in range(1 << 14)])


def exigir_minuto(agora: object) -> None:
    if type(agora) is not int:
        raise TypeError("as tentativas extras precisam da hora de quem recebe, em minutos Unix inteiros")


def decidir(opcoes: Opcoes, validos: np.ndarray, agora: int) -> Tuple[np.ndarray, np.ndarray]:
    """Tentativas extras, linha a linha. Devolve as palavras e o número da tentativa aceita (0: nenhuma).

    A hora é obrigatória: sem ela não há minuto plausível a exigir.
    """
    exigir_minuto(agora)
    primeira, segunda, ordem = opcoes
    linhas = np.arange(len(primeira))
    aceita = np.zeros(len(primeira), dtype=np.int64)
    saida = primeira.copy()

    def tentar(palavras: np.ndarray, resolvidas: np.ndarray, numero: int) -> None:
        novas = resolvidas & (aceita == 0) & conferir(palavras, validos, agora)
        saida[novas], aceita[novas] = palavras[novas], numero

    for numero, trocadas in enumerate(_TROCAS, 1):
        palavras = primeira.copy()
        for t in trocadas:
            palavras[linhas, ordem[:, t]] = segunda[linhas, ordem[:, t]]
        tentar(*corrigir(palavras), numero)
    for numero, (a, b) in enumerate(_APAGADOS, len(_TROCAS) + 1):
        tentar(apagar(primeira, ordem[:, a], ordem[:, b]), np.ones(len(primeira), dtype=bool), numero)
    return saida, aceita


# --- Medida no áudio ---------------------------------------------------------------------

def energias(audio: np.ndarray, inicio: int, escala: float, perfil: fm.Perfil) -> np.ndarray:
    """Energia de cada um dos 16 tons em 16 janelas: o fim do piloto e os 15 símbolos."""
    dur = perfil.dur_simbolo * escala
    t0 = (fm.DUR_VARREDURA + fm.DUR_PAUSA + fm.DUR_PILOTO + (fm.DUR_TOM if perfil.com_tom else 0)) * escala
    tam = int((dur - 0.006) * v1.TAXA)
    comecos = inicio + ((t0 + np.arange(-1, fm.N_SIMBOLOS) * dur + 0.003) * v1.TAXA).astype(int)
    if comecos[0] < 0 or comecos[-1] + tam > len(audio):
        raise ValueError("quadro cortado")
    freqs = modem.ALFABETO * v1.F0 / escala
    base = np.exp(-2j * np.pi * np.outer(freqs, np.arange(tam)) / v1.TAXA)
    return np.abs(audio[comecos[:, None] + np.arange(tam)] @ base.T) ** 2


def relogio(audio: np.ndarray, achado: modem.Achado, perfil: fm.Perfil) -> float:
    """Escala do relógio que concentra mais energia nos tons, medida no piloto e nos 15 símbolos."""
    escalas = achado.escala * (1 + PASSO_RELOGIO * np.arange(-ALCANCE_RELOGIO, ALCANCE_RELOGIO + 1))
    notas = []
    for e in escalas:
        en = energias(audio, achado.inicio, e, perfil)
        notas.append(en[0, PILOTO] + en[1:].max(axis=1).sum())
    i = int(np.clip(np.argmax(notas), 1, len(notas) - 2))
    a, b, c = notas[i - 1:i + 2]
    curva = a - 2 * b + c                                 # parábola pelos três pontos em volta do máximo
    return float(escalas[i] + (0.5 * (a - c) / curva if curva < 0 else 0.0) * PASSO_RELOGIO * achado.escala)


def simbolos(en: np.ndarray) -> Opcoes:
    """As opções de um quadro (uma linha só), já com o eco descontado."""
    ruido = np.median(en)                                 # a maior parte dos tons está calada
    antes, agora = np.maximum(en[:-1] - ruido, 0), en[1:]
    j = np.arange(fm.N_SIMBOLOS)
    # Eco: no tom que tocou na janela anterior e já não toca, quanto da energia ficou?
    lido = np.argmax(agora, axis=1)
    tocou = np.concatenate([[PILOTO], lido[:-1]])
    mudou = lido != tocou
    fracao = (agora[j, tocou] - ruido) / np.maximum(antes[j, tocou], 1e-30)
    sobra = float(np.clip(np.median(fracao[mudou]), 0, ECO_MAXIMO)) if mudou.any() else 0.0
    nota = agora - sobra * antes
    ordenado = np.argsort(nota, axis=1)
    primeira, segunda = ordenado[:, -1], ordenado[:, -2]
    a, b = nota[j, primeira], nota[j, segunda]
    return Opcoes(primeira[None], segunda[None], np.argsort((a - b) / np.maximum(a, 1e-30))[None])


def tentar_de_novo(audio: np.ndarray, achado: modem.Achado, escuta: Escuta) -> Tuple[List[int], int]:
    """As tentativas extras em um quadro que o receptor atual recusou: os símbolos e o número da tentativa."""
    en = energias(audio, achado.inicio, relogio(audio, achado, escuta.perfil), escuta.perfil)
    palavras, aceita = decidir(simbolos(en), enderecos_validos(escuta.sensores), escuta.agora)
    if not aceita[0]:
        raise ValueError("nenhuma tentativa passou no CRC com endereço do plano e minuto plausível")
    return [int(s) for s in palavras[0]], int(aceita[0])


def ler(audio: np.ndarray, achado: modem.Achado, escuta: Escuta) -> Tuple[dict, int]:
    """A medida de um quadro e a tentativa que a achou (0: a leitura do receptor atual), ou ValueError.

    Sem a hora de quem recebe não há como exigir
    minuto plausível, e por isso não há tentativa extra.
    """
    medida, sensores = None, escuta.sensores
    try:
        medida = modem.demodular(audio, achado, escuta.perfil, (sensores[0].faixa[0], sensores[-1].faixa[1]))
        interpretar(medida, sensores)
        return medida, 0
    except ValueError:
        if escuta.agora is None:
            raise
    palavra, tentativa = tentar_de_novo(audio, achado, escuta)
    return {"simbolos": palavra, "razao_valor": medida["razao_valor"] if medida else None}, tentativa


def receber(audio: np.ndarray, perfil: fm.Perfil = fm.Perfil(), agora: Optional[int] = None) -> Dict[str, list]:
    """Como v2.receber.receber, com as tentativas extras quando `agora` (minuto Unix) é dado.

    Cada leitura traz a mais o campo `tentativa` (0: a leitura do receptor atual).
    """
    if agora is not None:
        exigir_minuto(agora)
    escuta = Escuta(perfil, v1.carregar_plano(), agora)
    leituras, rejeitados = [], []
    for achado in modem.localizar(audio):
        try:
            medida, tentativa = ler(audio, achado, escuta)
            leituras.append({**interpretar(medida, escuta.sensores), "tentativa": tentativa})
        except ValueError as erro:
            rejeitados.append({"segundo": round(achado.inicio / v1.TAXA, 3), "motivo": str(erro)})
    return {"leituras": leituras, "rejeitados": rejeitados}


def _minuto(texto: str) -> int:
    try:
        hora = datetime.strptime(texto, "%Y-%m-%dT%H:%MZ")
    except ValueError:
        raise argparse.ArgumentTypeError(f"hora inválida: {texto!r}; use AAAA-MM-DDTHH:MMZ") from None
    return int(hora.replace(tzinfo=timezone.utc).timestamp()) // 60


if __name__ == "__main__":
    opcoes = argparse.ArgumentParser(prog="python3 -m nautam_elo.v2.receber_suave")
    opcoes.add_argument("audio", help="arquivo WAV")
    opcoes.add_argument("--agora", type=_minuto, metavar="AAAA-MM-DDTHH:MMZ", help="hora UTC de quem recebe")
    opcoes.add_argument("--com-tom", action="store_true", help="quadro com tom de valor")
    a = opcoes.parse_args()
    saida = receber(ler_wav(a.audio), fm.Perfil(a.com_tom), a.agora)
    print(json.dumps(saida, ensure_ascii=False, indent=2))
    raise SystemExit(0 if saida["leituras"] and not saida["rejeitados"] else 1)
