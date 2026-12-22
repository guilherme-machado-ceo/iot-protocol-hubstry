"""Onda e detecção. O transmissor usa só modular(); o receptor, só demodular().

A grade entra como parâmetro para que a mesma
engenharia sirva à grade harmônica e à grade uniforme da comparação.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence

import numpy as np

from nautam_elo import formato as fm

AMPLITUDE = 0.5
# No ruído puro a nota tem desvio de 1/raiz(4800) = 0,014; 0,08 fica a 5,5 desvios.
LIMIAR_VARREDURA = 0.08


@dataclass(frozen=True)
class Grade:
    """Intervalos dos sensores, alfabeto dos dados e duração do tom de valor."""
    sensores: Sequence[fm.Sensor]
    alfabeto: Sequence[float]
    dur_valor: float = fm.DUR_VALOR


def tom(freq: float, dur: float) -> np.ndarray:
    n = int(round(dur * fm.TAXA))
    onda = np.sin(2 * np.pi * freq * np.arange(n) / fm.TAXA)
    return onda * fm.envelope(n)


def modular(razao_valor: float, simbolos: Sequence[int], grade: Grade) -> np.ndarray:
    pausa = np.zeros(int(fm.DUR_PAUSA * fm.TAXA))
    partes = [fm.varredura(), pausa, tom(fm.F0, fm.DUR_PILOTO),
              tom(fm.F0 * razao_valor, grade.dur_valor)]
    partes += [tom(fm.F0 * float(grade.alfabeto[s]), fm.DUR_SIMBOLO) for s in simbolos]
    return AMPLITUDE * np.concatenate(partes)


def _pico(trecho: np.ndarray, lo: float, hi: float) -> float:
    """Frequência do tom mais forte entre lo e hi, com interpolação parabólica."""
    n = 1 << 18
    esp = np.abs(np.fft.rfft(trecho * np.hanning(len(trecho)), n))
    i0, i1 = max(1, int(lo * n / fm.TAXA)), int(np.ceil(hi * n / fm.TAXA))
    i = i0 + int(np.argmax(esp[i0:i1 + 1]))
    a, b, c = np.log(esp[i - 1:i + 2] + 1e-30)
    denom = a - 2 * b + c
    return (i + (0.5 * (a - c) / denom if denom else 0.0)) * fm.TAXA / n


def ler_simbolo(trecho: np.ndarray, freqs: np.ndarray) -> int:
    """Qual dos tons do alfabeto tem mais energia no trecho."""
    base = np.exp(-2j * np.pi * np.outer(freqs, np.arange(len(trecho))) / fm.TAXA)
    return int(np.argmax(np.abs(base @ trecho)))


def localizar(audio: np.ndarray) -> List[int]:
    """Início de cada quadro, pela semelhança com a varredura conhecida."""
    ref = fm.varredura()
    if len(audio) < len(ref):
        return []
    n = 1 << int(np.ceil(np.log2(len(audio) + len(ref))))
    corr = np.fft.irfft(np.fft.rfft(audio, n) * np.conj(np.fft.rfft(ref, n)), n)
    corr = corr[:len(audio) - len(ref) + 1]
    acum = np.concatenate([[0.0], np.cumsum(audio ** 2)])
    energia = np.maximum(acum[len(ref):] - acum[:-len(ref)], 1e-9)
    nota = np.abs(corr) / np.sqrt(energia * np.sum(ref ** 2))
    # Do mais forte ao mais fraco; dentro de um quadro não pode começar outro.
    minimo = int(fm.DUR_QUADRO * fm.TAXA)
    inicios: List[int] = []
    nota = nota.copy()
    while True:
        i = int(np.argmax(nota))
        if nota[i] < LIMIAR_VARREDURA:
            return sorted(inicios)
        inicios.append(i)
        nota[max(0, i - minimo):i + minimo] = 0.0


def demodular(audio: np.ndarray, inicio: int, grade: Grade) -> Dict[str, object]:
    """Mede piloto, tom de valor e símbolos. Não consulta nada além do áudio."""
    seg = lambda t, d: audio[max(0, inicio + int(t * fm.TAXA)):  # noqa: E731
                             inicio + int((t + d) * fm.TAXA)]
    folga = 0.010
    t = fm.DUR_VARREDURA + fm.DUR_PAUSA
    piloto = _pico(seg(t + folga, fm.DUR_PILOTO - 2 * folga), 0.97 * fm.F0, 1.03 * fm.F0)
    escala = fm.F0 / piloto  # > 1 quando o áudio chegou esticado
    t = (t + fm.DUR_PILOTO) * escala
    lo = min(s.faixa[0] for s in grade.sensores) * piloto
    hi = max(s.faixa[1] for s in grade.sensores) * piloto
    razao = _pico(seg(t + folga, grade.dur_valor * escala - 2 * folga), lo, hi) / piloto
    t += grade.dur_valor * escala

    simbolos = []
    freqs = np.array([float(r) for r in grade.alfabeto]) * piloto
    for k in range(fm.N_SIMBOLOS):
        trecho = seg(t + (k * fm.DUR_SIMBOLO + 0.003) * escala,
                     (fm.DUR_SIMBOLO - 0.006) * escala)
        if len(trecho) < int(0.030 * fm.TAXA):
            raise ValueError("quadro cortado")
        simbolos.append(ler_simbolo(trecho, freqs))
    return {"piloto_hz": piloto, "razao_valor": razao, "simbolos": simbolos}
