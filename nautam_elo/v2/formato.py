"""Formato do quadro da versão 2: mesma duração e mesma energia da versão 1.

    varredura longa | piloto f0 | [tom de valor] | 15 símbolos

O que muda em relação à versão 1:

* varredura de início com 200 ms, em vez de 100 ms, e descendente: um receptor
  de uma versão não confunde o quadro da outra;
* mensagem compacta em 13 símbolos: endereço no H16 e valor (14 bits), minuto
  (22 bits) e CRC-16 (código de verificação de erro);
* 2 símbolos de paridade (Reed-Solomon em GF(16)), que corrigem 1 símbolo errado.
  O CRC confere o resultado depois da correção.

O tom de valor é opcional. Com ele, os símbolos ficam mais curtos.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import List, NamedTuple

import numpy as np

from nautam_elo import formato as v1
from nautam_elo.arvore import NOS

DUR_VARREDURA = 0.200
DUR_PAUSA = 0.020
DUR_PILOTO = 0.100
DUR_TOM = 0.200
VARREDURA_HZ = (5_000.0, 1_000.0)
N_DADOS, N_PARIDADE = 13, 2
N_SIMBOLOS = N_DADOS + N_PARIDADE

RAZOES = sorted(NOS)                 # as 159 razões, do grave para o agudo
VALORES = 81                         # -20 a 60 °C ou 0 a 80 nós, de 1 em 1
EPOCA = 29934720                   # 2026-12-01T00:00Z, em minutos Unix
BITS_MINUTO = 22                     # quase 8 anos a partir da época


@dataclass(frozen=True)
class Perfil:
    com_tom: bool = False

    @property
    def dur_simbolo(self) -> float:
        usado = DUR_VARREDURA + DUR_PAUSA + DUR_PILOTO + (DUR_TOM if self.com_tom else 0)
        return (v1.DUR_QUADRO - usado) / N_SIMBOLOS


class Mensagem(NamedTuple):
    razao: Fraction
    minuto_unix: int
    passo: int   # valor menos o mínimo da grandeza, de 0 a 80


# --- Corretor de erro: Reed-Solomon (15, 13) em GF(16) -----------------------------

_EXP = [1]
for _ in range(14):
    _d = _EXP[-1] << 1
    _EXP.append(_d ^ 0b10011 if _d & 16 else _d)
_LOG = {x: i for i, x in enumerate(_EXP)}


def _inteiro_entre(valor: object, minimo: int, maximo: int) -> bool:
    """Inteiro estrito: True e 1.0 não contam como 1."""
    return type(valor) is int and minimo <= valor <= maximo


def _exigir_simbolos(simbolos: List[int], quantos: int) -> None:
    if len(simbolos) != quantos or not all(_inteiro_entre(s, 0, 15) for s in simbolos):
        raise ValueError(f"são precisos {quantos} símbolos inteiros de 0 a 15")


def _vezes(a: int, b: int) -> int:
    return _EXP[(_LOG[a] + _LOG[b]) % 15] if a and b else 0


def _sindromes(simbolos: List[int]) -> tuple:
    s0 = s1 = 0
    for i, c in enumerate(simbolos):
        s0 ^= c
        s1 ^= _vezes(c, _EXP[i])
    return s0, s1


def proteger(dados: List[int]) -> List[int]:
    """Acrescenta 2 símbolos para que as duas síndromes deem zero."""
    _exigir_simbolos(dados, N_DADOS)
    s0, s1 = _sindromes(dados)
    a, b = _EXP[N_DADOS], _EXP[N_DADOS + 1]
    # p + q = s0  e  a.p + b.q = s1
    q = _vezes(s1 ^ _vezes(a, s0), _EXP[-_LOG[a ^ b] % 15])
    return [*dados, s0 ^ q, q]


def corrigir(simbolos: List[int]) -> List[int]:
    """Desfaz até 1 símbolo errado. Mais do que isso: ValueError ou CRC errado."""
    _exigir_simbolos(simbolos, N_SIMBOLOS)
    s0, s1 = _sindromes(simbolos)
    if s0 == s1 == 0:
        return simbolos[:N_DADOS]
    if not s0 or not s1:
        raise ValueError("mais de um símbolo errado")
    onde = (_LOG[s1] - _LOG[s0]) % 15
    certo = list(simbolos)
    certo[onde] ^= s0
    return certo[:N_DADOS]


# --- Mensagem ----------------------------------------------------------------------

def _bits(valor: int, n: int) -> List[int]:
    if not 0 <= valor < 1 << n:
        raise ValueError(f"{valor} não cabe em {n} bits")
    return [valor >> i & 1 for i in range(n - 1, -1, -1)]


def _inteiro(bits: List[int]) -> int:
    return int("".join(map(str, bits)), 2)


def codificar(m: Mensagem) -> List[int]:
    if not isinstance(m.razao, Fraction) or m.razao not in NOS:
        raise ValueError("endereço fora do H16")
    if not _inteiro_entre(m.passo, 0, VALORES - 1):
        raise ValueError("valor fora da faixa do plano")
    if not _inteiro_entre(m.minuto_unix, EPOCA, EPOCA + (1 << BITS_MINUTO) - 1):
        raise ValueError("minuto fora da faixa suportada")
    corpo = _bits(RAZOES.index(m.razao) * VALORES + m.passo, 14) + _bits(m.minuto_unix - EPOCA, BITS_MINUTO)
    todos = corpo + _bits(v1.crc16(corpo), 16)
    return proteger([_inteiro(todos[i:i + 4]) for i in range(0, len(todos), 4)])


def decodificar(simbolos: List[int]) -> Mensagem:
    bits = [b for s in corrigir(simbolos) for b in _bits(s, 4)]
    corpo, crc = bits[:-16], _inteiro(bits[-16:])
    if v1.crc16(corpo) != crc:
        raise ValueError("CRC não confere")
    indice, passo = divmod(_inteiro(corpo[:14]), VALORES)
    if indice >= len(RAZOES):
        raise ValueError("endereço inexistente")
    return Mensagem(RAZOES[indice], _inteiro(corpo[14:]) + EPOCA, passo)


def varredura(escala: float = 1.0) -> np.ndarray:
    """Varredura como ela chega a um receptor cujo relógio difere por `escala`."""
    t = np.arange(round(DUR_VARREDURA * escala * v1.TAXA)) / v1.TAXA / escala
    f1, f2 = VARREDURA_HZ
    return np.sin(2 * np.pi * (f1 * t + (f2 - f1) * t * t / (2 * DUR_VARREDURA))) * v1.envelope(len(t))
