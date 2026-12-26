"""Onda e detecção da versão 2."""

from __future__ import annotations

from fractions import Fraction
from functools import lru_cache
from typing import List, NamedTuple, Optional, Tuple

import numpy as np

from nautam_elo import formato as v1
from nautam_elo.modem import AMPLITUDE, ler_simbolo, pico, tom
from nautam_elo.v2 import formato as fm

ALFABETO = np.array([float(r) for r in v1.ALFABETO])
# Relógio até 1% diferente: a varredura longa só é reconhecida perto da escala certa.
ESCALAS = (1.0, 0.996, 1.004, 0.992, 1.008, 0.988, 1.012)
LIMIAR = 0.055   # no ruído puro o desvio é 1/raiz(9600) = 0,0102: são 5,4 desvios


class Achado(NamedTuple):
    inicio: int
    escala: float


def _exigir_razao(razao: object) -> None:
    """O tom de valor precisa caber abaixo de metade da taxa de amostragem."""
    numero = isinstance(razao, (int, float, Fraction)) and not isinstance(razao, bool)
    if not numero or not 0 < razao < v1.TAXA / (2 * v1.F0):
        raise ValueError("a razão do tom de valor precisa ser um número maior que 0 e menor que 10")


def modular(m: fm.Mensagem, razao_valor: Optional[float], perfil: fm.Perfil) -> np.ndarray:
    if perfil.com_tom:
        _exigir_razao(razao_valor)
    partes = [fm.varredura(), np.zeros(round(fm.DUR_PAUSA * v1.TAXA)), tom(v1.F0, fm.DUR_PILOTO)]
    if perfil.com_tom:
        partes.append(tom(v1.F0 * float(razao_valor), fm.DUR_TOM))
    partes += [tom(v1.F0 * ALFABETO[s], perfil.dur_simbolo) for s in fm.codificar(m)]
    return AMPLITUDE * np.concatenate(partes)


@lru_cache(maxsize=32)
def _referencia(escala: float, n: int) -> Tuple[np.ndarray, int]:
    onda = fm.varredura(escala)
    return np.conj(np.fft.rfft(onda / np.linalg.norm(onda), n)), len(onda)


def _notas(audio: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Semelhança com a varredura em cada instante, na melhor das escalas."""
    maior = round(fm.DUR_VARREDURA * max(ESCALAS) * v1.TAXA) + 1
    n = 1 << int(np.ceil(np.log2(len(audio) + maior)))
    espectro = np.fft.rfft(audio, n)
    acum = np.concatenate([[0.0], np.cumsum(audio ** 2)])
    util = len(audio) - maior + 1
    melhor, qual = np.zeros(util), np.zeros(util, dtype=int)
    for i, escala in enumerate(ESCALAS):
        ref, tam = _referencia(escala, n)
        energia = np.maximum(acum[tam:tam + util] - acum[:util], 1e-9)
        nota = np.abs(np.fft.irfft(espectro * ref, n)[:util]) / np.sqrt(energia)
        sobe = nota > melhor
        melhor[sobe], qual[sobe] = nota[sobe], i
    return melhor, qual


def localizar(audio: np.ndarray) -> List[Achado]:
    if len(audio) < v1.DUR_QUADRO * 0.985 * v1.TAXA:
        return []
    nota, qual = _notas(audio)
    minimo, achados = int(v1.DUR_QUADRO * v1.TAXA), []
    while True:
        i = int(np.argmax(nota))
        if nota[i] < LIMIAR:
            return sorted(achados)
        achados.append(Achado(i, ESCALAS[qual[i]]))
        nota[max(0, i - minimo):i + minimo] = 0.0


def demodular(audio: np.ndarray, achado: Achado, perfil: fm.Perfil,
              faixa: Tuple[float, float]) -> dict:
    """Piloto, tom de valor (se houver) e símbolos, medidos só no áudio."""
    def seg(t: float, dur: float) -> np.ndarray:
        ini = achado.inicio + int(t * v1.TAXA)
        return audio[max(0, ini):ini + int(dur * v1.TAXA)]
    folga, t = 0.004, (fm.DUR_VARREDURA + fm.DUR_PAUSA) * achado.escala
    centro = v1.F0 / achado.escala
    piloto = pico(seg(t + folga, fm.DUR_PILOTO - 2 * folga), 0.994 * centro, 1.006 * centro)
    escala = v1.F0 / piloto
    t = (fm.DUR_VARREDURA + fm.DUR_PAUSA + fm.DUR_PILOTO) * escala
    razao = None
    if perfil.com_tom:
        trecho = seg(t + folga, fm.DUR_TOM * escala - 2 * folga)
        razao = pico(trecho, faixa[0] * piloto, faixa[1] * piloto) / piloto
        t += fm.DUR_TOM * escala
    dur, simbolos = perfil.dur_simbolo * escala, []
    for k in range(fm.N_SIMBOLOS):
        trecho = seg(t + k * dur + 0.003, dur - 0.006)
        if len(trecho) < 0.75 * perfil.dur_simbolo * v1.TAXA:
            raise ValueError("quadro cortado")
        simbolos.append(ler_simbolo(trecho, ALFABETO * piloto))
    return {"piloto_hz": piloto, "razao_valor": razao, "simbolos": simbolos}
