"""Comparação honesta: grade harmônica contra grade uniforme.

    python3 -m nautam_elo.comparar resultado.json

Só a grade muda. Mesmas leituras reais, mesma energia, duração, banda, piloto,
receptor e a MESMA sequência de ruído. O canal é emulado em software (ruído
branco gaussiano com semente fixa, ou relógio adiantado); as leituras são reais.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Dict, List

import numpy as np

from nautam_elo import formato as fm
from nautam_elo import metar, modem
from nautam_elo.receber import interpretar, sensor_pelo_tom

AMOSTRA = Path(__file__).parent / "amostras" / "metar-2026-12-22.json"
SNRS_DB = [-6, -10, -14, -16, -18, -20, -22, -24]
RELOGIOS = [0.997, 1.003, 0.99, 1.01]
REPETICOES = 50


@dataclass(frozen=True)
class Canal:
    """Canal emulado: ruído branco (se houver) e relógio do receptor."""
    snr_db: float | None = None
    relogio: float = 1.0


def grade_uniforme(sensores: List[fm.Sensor]) -> List[fm.Sensor]:
    """Mesma ordem e mesma banda total, dividida em faixas de largura igual."""
    lo, hi = sensores[0].faixa[0], sensores[-1].faixa[1]
    bordas = np.linspace(lo, hi, len(sensores) + 1)
    return [replace(s, faixa=(float(a), float(b)))
            for s, a, b in zip(sensores, bordas, bordas[1:])]


def grades() -> Dict[str, tuple]:
    sensores = fm.carregar_plano()
    uniforme = [float(x) for x in np.linspace(float(fm.ALFABETO[0]), float(fm.ALFABETO[-1]), 16)]
    return {"harmonica": (sensores, [float(r) for r in fm.ALFABETO]),
            "uniforme": (grade_uniforme(sensores), uniforme)}


def leituras_reais() -> Dict[str, dict]:
    g = json.loads(AMOSTRA.read_text(encoding="utf-8"))
    estacoes = sorted({s.estacao for s in fm.carregar_plano()})
    return metar.validar(g["registros"], estacoes,
                         datetime.fromisoformat(g["lido_em"]).timestamp())[0]


def esticar(audio: np.ndarray, fator: float) -> np.ndarray:
    """Relógio do receptor diferente do relógio do transmissor."""
    pos = np.arange(int(len(audio) * fator)) / fator
    # Interpolação por FFT (4x) antes da linear, para não criar distorção própria.
    n = len(audio)
    fino = np.fft.irfft(np.fft.rfft(audio), 8 * n) * 8
    return np.interp(pos * 8, np.arange(8 * n), fino)


def _onda(s: fm.Sensor, leitura: dict, alfabeto: List[float], relogio: float) -> np.ndarray:
    valor = leitura[s.grandeza.nome]
    simbolos = fm.codificar(s.razao, leitura["minuto_unix"], valor)
    onda = modem.modular(fm.valor_para_razao(s, valor), simbolos, alfabeto)
    onda = np.concatenate([np.zeros(960), onda, np.zeros(960)])
    return onda if relogio == 1.0 else esticar(onda, relogio)


def _com_ruido(onda: np.ndarray, snr_db: float | None, semente: list) -> np.ndarray:
    if snr_db is None:
        return onda
    ruido = np.random.default_rng(semente).standard_normal(len(onda))
    return onda + ruido * np.sqrt(np.mean(onda ** 2) / 10 ** (snr_db / 10))


def _avaliar(sinal: np.ndarray, s: fm.Sensor, valor: int, grade: tuple) -> dict:
    """O que o receptor concluiu de um quadro, confrontado com o que foi enviado."""
    sensores, alfabeto = grade
    nota = {"completo": False, "errado": False, "sensor": False, "pais": False, "erro": None}
    try:
        medida = modem.demodular(sinal, modem.localizar(sinal)[0], sensores, alfabeto)
    except (IndexError, ValueError):
        return nota
    tom = sensor_pelo_tom(medida["razao_valor"], sensores)
    nota["pais"] = getattr(tom, "pais", None) == s.pais
    nota["sensor"] = tom is s
    if tom is s:
        nota["erro"] = abs(fm.razao_para_valor(s, medida["razao_valor"]) - valor)
    try:
        saida = interpretar(medida, sensores)
    except ValueError:
        return nota
    nota["completo"] = (saida["endereco"], saida["valor"]) == (str(s.razao), valor)
    nota["errado"] = not nota["completo"]
    return nota


def ensaio(grade: tuple, boas: Dict[str, dict], repeticoes: int,
           canal: Canal) -> Dict[str, float]:
    notas: List[dict] = []
    ativos = [(i, s) for i, s in enumerate(grade[0]) if s.estacao in boas]
    for i, s in ativos:
        onda = _onda(s, boas[s.estacao], grade[1], canal.relogio)
        valor = boas[s.estacao][s.grandeza.nome]
        notas += [_avaliar(_com_ruido(onda, canal.snr_db, [i, rep]), s, valor, grade)
                  for rep in range(repeticoes)]
    erros = [n["erro"] for n in notas if n["erro"] is not None]
    pct = {c: round(100 * sum(n[c] for n in notas) / len(notas), 1)
           for c in ("completo", "sensor", "pais")}
    return {"quadros": len(notas), "completos_pct": pct["completo"],
            "aceitos_errados": sum(n["errado"] for n in notas),
            "so_pelo_tom_sensor_pct": pct["sensor"], "so_pelo_tom_pais_pct": pct["pais"],
            "erro_mediano_do_tom": round(float(np.median(erros)), 2) if erros else None}


def comparar(repeticoes: int = REPETICOES) -> dict:
    boas = leituras_reais()
    saida: dict = {"canal": "emulado em software", "leituras": "reais (NOAA, METAR)",
                   "ruido": {}, "relogio": {}}
    for nome, grade in grades().items():
        saida["ruido"][nome] = {f"{db} dB": ensaio(grade, boas, repeticoes, Canal(snr_db=db))
                                for db in SNRS_DB}
        saida["relogio"][nome] = {f"{(r - 1) * 100:+.1f}%": ensaio(grade, boas, 1, Canal(relogio=r))
                                  for r in RELOGIOS}
    return saida


if __name__ == "__main__":
    texto = json.dumps(comparar(), ensure_ascii=False, indent=2)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(texto + "\n", encoding="utf-8")
    print(texto)
