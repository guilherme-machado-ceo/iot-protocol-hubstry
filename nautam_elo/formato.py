"""Formato público do quadro: o que transmissor e receptor combinam de antemão.

Um quadro leva uma leitura:

    varredura | piloto f0 | tom de valor | 17 símbolos de dados

* varredura: marca o início e permite achar o quadro no áudio;
* piloto: a frequência fundamental. O receptor mede tudo em relação a ela;
* tom de valor: um único tom, de frequência contínua. O galho (intervalo entre
  razões do H16) em que ele cai diz QUEM fala (país, porto e sensor) e a posição
  dentro do galho diz QUANTO. Em geral não coincide com uma das 159 razões;
* dados: endereço, hora e valor em 68 bits, com CRC-16 (código de verificação
  de erro), em tons escolhidos no H16. Confirma o que o tom de valor disse.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

from nautam_elo.arvore import NOS, descende, galho

TAXA = 48_000
F0 = 2_400.0
VERSAO = 1

DUR_VARREDURA = 0.100
DUR_PAUSA = 0.020
DUR_PILOTO = 0.200
DUR_VALOR = 0.200
DUR_SIMBOLO = 0.040
VARREDURA_HZ = (1_000.0, 5_000.0)

N_SIMBOLOS = 17
DUR_QUADRO = (DUR_VARREDURA + DUR_PAUSA + DUR_PILOTO + DUR_VALOR
              + N_SIMBOLOS * DUR_SIMBOLO)
DUR_ENTRE_QUADROS = 0.060

# As 16 razões do H16 entre 1/2 e 5/2 com o maior afastamento mínimo (1/8).
ALFABETO = [Fraction(t) for t in (
    "1/2 5/8 3/4 7/8 1 9/8 5/4 11/8 3/2 13/8 7/4 15/8 2 15/7 16/7 5/2").split()]

GUARDA = 0.10  # fração de cada lado do galho que fica vazia


@dataclass(frozen=True)
class Grandeza:
    nome: str
    unidade: str
    minimo: float
    maximo: float


@dataclass(frozen=True)
class Sensor:
    pais: str
    porto: str
    estacao: str
    grandeza: Grandeza
    razao: Fraction          # endereço: uma razão a/b do H16
    faixa: Tuple[float, float]  # faixa do tom de valor, em múltiplos de f0


TEMPERATURA = Grandeza("temperatura", "°C", -20, 60)
VENTO = Grandeza("vento", "nós", 0, 80)


def _filho(razao: Fraction, lado: str) -> Fraction:
    alvo = NOS[razao][0] + lado
    return next(r for r, no in NOS.items() if no[0] == alvo)


def _sensores_do_porto(pais: dict, porto: dict) -> List[Sensor]:
    no_pais, no_porto = Fraction(pais["razao"]), Fraction(porto["razao"])
    if no_porto == no_pais or not descende(no_porto, no_pais):
        raise ValueError(f"{porto['nome']} está fora do galho de {pais['nome']}")
    sensores = []
    for lado, grandeza in (("E", TEMPERATURA), ("D", VENTO)):
        no = _filho(no_porto, lado)
        lo, hi = galho(no)
        if hi is None:
            raise ValueError(f"o galho de {no} não tem limite superior")
        sensores.append(Sensor(pais["nome"], porto["nome"], porto["estacao"],
                               grandeza, no, (float(lo), float(hi))))
    return sensores


def _recusar_sobreposicao(sensores: List[Sensor]) -> None:
    for a, b in zip(sensores, sensores[1:]):
        if a.faixa[1] > b.faixa[0] + 1e-12:
            raise ValueError(f"galhos sobrepostos: {a.razao} e {b.razao}")


def carregar_plano(arquivo: Path = Path(__file__).with_name("portos.json")) -> List[Sensor]:
    """Lê o plano de endereços e confere a hierarquia pela própria matemática."""
    plano = json.loads(arquivo.read_text(encoding="utf-8"))
    pares = [(pais, porto) for pais in plano["paises"] for porto in pais["portos"]]
    sensores = [s for pais, porto in pares for s in _sensores_do_porto(pais, porto)]
    sensores.sort(key=lambda s: s.faixa)
    _recusar_sobreposicao(sensores)
    return sensores


def valor_para_razao(sensor: Sensor, valor: float) -> float:
    g = sensor.grandeza
    if not g.minimo <= valor <= g.maximo:
        raise ValueError(f"{g.nome} {valor} fora da faixa {g.minimo} a {g.maximo}")
    lo, hi = sensor.faixa
    pos = GUARDA + (1 - 2 * GUARDA) * (valor - g.minimo) / (g.maximo - g.minimo)
    return lo + (hi - lo) * pos


def razao_para_valor(sensor: Sensor, razao: float) -> float:
    g = sensor.grandeza
    lo, hi = sensor.faixa
    pos = ((razao - lo) / (hi - lo) - GUARDA) / (1 - 2 * GUARDA)
    return g.minimo + pos * (g.maximo - g.minimo)


def crc16(bits: List[int]) -> int:
    """CRC-16/CCITT-FALSE, calculado bit a bit."""
    crc = 0xFFFF
    for bit in bits:
        topo = (crc >> 15) & 1
        crc = (crc << 1) & 0xFFFF
        if topo ^ bit:
            crc ^= 0x1021
    return crc


def _bits(valor: int, n: int) -> List[int]:
    if not 0 <= valor < (1 << n):
        raise ValueError(f"{valor} não cabe em {n} bits")
    return [(valor >> i) & 1 for i in range(n - 1, -1, -1)]


def _inteiro(bits: List[int]) -> int:
    n = 0
    for bit in bits:
        n = (n << 1) | bit
    return n


def codificar(razao: Fraction, minuto_unix: int, valor: int) -> List[int]:
    """Endereço (a, b), minuto UTC e valor inteiro viram 17 símbolos de 4 bits."""
    corpo = (_bits(VERSAO, 4) + _bits(razao.numerator - 1, 4)
             + _bits(razao.denominator - 1, 4) + _bits(minuto_unix, 28)
             + _bits(valor + 2048, 12))
    todos = corpo + _bits(crc16(corpo), 16)
    return [_inteiro(todos[i:i + 4]) for i in range(0, len(todos), 4)]


def decodificar(simbolos: List[int]) -> Dict[str, object]:
    """Inverso de codificar(). Levanta ValueError se a verificação não bater."""
    bits = [b for s in simbolos for b in _bits(s, 4)]
    corpo, crc = bits[:-16], _inteiro(bits[-16:])
    if crc16(corpo) != crc:
        raise ValueError("CRC não confere")
    if _inteiro(corpo[:4]) != VERSAO:
        raise ValueError("versão desconhecida")
    return {"razao": Fraction(_inteiro(corpo[4:8]) + 1, _inteiro(corpo[8:12]) + 1),
            "minuto_unix": _inteiro(corpo[12:40]),
            "valor": _inteiro(corpo[40:52]) - 2048}


def envelope(n: int) -> np.ndarray:
    """Subida e descida suaves de 3 ms, para não gerar estalo."""
    rampa = int(0.003 * TAXA)
    env = np.ones(n)
    env[:rampa] = 0.5 - 0.5 * np.cos(np.pi * np.arange(rampa) / rampa)
    env[-rampa:] = env[:rampa][::-1]
    return env


def varredura(escala: float = 1.0) -> np.ndarray:
    t = np.arange(int(round(DUR_VARREDURA * escala * TAXA))) / TAXA / escala
    f1, f2 = VARREDURA_HZ
    fase = 2 * np.pi * (f1 * t + (f2 - f1) * t * t / (2 * DUR_VARREDURA))
    return np.sin(fase) * envelope(len(t))
