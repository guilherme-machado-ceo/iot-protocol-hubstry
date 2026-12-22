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


NIVEIS = ("pais", "porto", "sensor", "valor", "horario", "mensagem_integral")
PELOS_DADOS = ("sensor_nos_dados", "endereco_e_valor_nos_dados")


@dataclass(frozen=True)
class Canal:
    """Canal emulado (ruído branco e relógio do receptor) e níveis a medir nele."""
    snr_db: float | None = None
    relogio: float = 1.0
    niveis: tuple = NIVEIS


def grade_uniforme(sensores: List[fm.Sensor]) -> List[fm.Sensor]:
    """Mesma ordem e mesma banda total, dividida em faixas de largura igual."""
    lo, hi = sensores[0].faixa[0], sensores[-1].faixa[1]
    bordas = np.linspace(lo, hi, len(sensores) + 1)
    return [replace(s, faixa=(float(a), float(b)))
            for s, a, b in zip(sensores, bordas, bordas[1:])]


def grades(dur_valor: float = fm.DUR_VALOR) -> Dict[str, modem.Grade]:
    sensores = fm.carregar_plano()
    uniforme = [float(x) for x in np.linspace(float(fm.ALFABETO[0]), float(fm.ALFABETO[-1]), 16)]
    return {"harmonica": modem.Grade(sensores, [float(r) for r in fm.ALFABETO], dur_valor),
            "uniforme": modem.Grade(grade_uniforme(sensores), uniforme, dur_valor)}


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


def onda_do_quadro(s: fm.Sensor, leitura: dict, grade: modem.Grade, relogio: float) -> np.ndarray:
    valor = leitura[s.grandeza.nome]
    simbolos = fm.codificar(s.razao, leitura["minuto_unix"], valor)
    onda = modem.modular(fm.valor_para_razao(s, valor), simbolos, grade)
    onda = np.concatenate([np.zeros(960), onda, np.zeros(960)])
    return onda if relogio == 1.0 else esticar(onda, relogio)


def com_ruido(onda: np.ndarray, snr_db: float | None, semente: list) -> np.ndarray:
    if snr_db is None:
        return onda
    ruido = np.random.default_rng(semente).standard_normal(len(onda))
    return onda + ruido * np.sqrt(np.mean(onda ** 2) / 10 ** (snr_db / 10))


SIMBOLOS_ENDERECO = slice(1, 3)   # 8 bits da razão a/b
SIMBOLOS_HORARIO = slice(3, 10)  # 28 bits do minuto UTC
SIMBOLOS_VALOR = slice(10, 13)   # 12 bits
TOLERANCIA_VALOR = 1.0           # °C ou nó


def _niveis_do_tom(razao: float, s: fm.Sensor, valor: int, sensores: List[fm.Sensor]) -> dict:
    """O que o tom de valor informa sozinho, sem verificação de erro."""
    tom = sensor_pelo_tom(razao, sensores)
    nota = {"pais": getattr(tom, "pais", None) == s.pais,
            "porto": getattr(tom, "estacao", None) == s.estacao, "sensor": tom is s}
    if tom is s:
        nota["erro"] = abs(fm.razao_para_valor(s, razao) - valor)
        nota["valor"] = nota["erro"] <= TOLERANCIA_VALOR
    return nota


def avaliar(sinal: np.ndarray, s: fm.Sensor, leitura: dict, grade: modem.Grade) -> dict:
    """O que o receptor concluiu de um quadro, confrontado com o que foi enviado."""
    sensores = grade.sensores
    valor = leitura[s.grandeza.nome]
    nota = {"grandeza": s.grandeza.nome, "errado": False}
    try:
        medida = modem.demodular(sinal, modem.localizar(sinal)[0], grade)
    except (IndexError, ValueError):
        return nota
    nota.update(_niveis_do_tom(medida["razao_valor"], s, valor, sensores))
    enviados = fm.codificar(s.razao, leitura["minuto_unix"], valor)
    igual = lambda parte: medida["simbolos"][parte] == enviados[parte]  # noqa: E731
    nota["horario"] = igual(SIMBOLOS_HORARIO)
    nota["sensor_nos_dados"] = igual(SIMBOLOS_ENDERECO)
    nota["valor_nos_dados"] = igual(SIMBOLOS_VALOR)
    nota["endereco_e_valor_nos_dados"] = nota["sensor_nos_dados"] and nota["valor_nos_dados"]
    try:
        interpretar(medida, sensores)
    except ValueError:
        return nota
    nota["mensagem_integral"] = medida["simbolos"] == enviados
    nota["errado"] = not nota["mensagem_integral"]
    return nota


def _mediana(notas: List[dict], grandeza: str) -> float | None:
    erros = [n["erro"] for n in notas if n["grandeza"] == grandeza and "erro" in n]
    return round(float(np.median(erros)), 2) if erros else None


def ensaio(grade: modem.Grade, boas: Dict[str, dict], repeticoes: int,
           canal: Canal) -> Dict[str, object]:
    notas: List[dict] = []
    ativos = [(i, s) for i, s in enumerate(grade.sensores) if s.estacao in boas]
    for i, s in ativos:
        onda = onda_do_quadro(s, boas[s.estacao], grade, canal.relogio)
        notas += [avaliar(com_ruido(onda, canal.snr_db, [i, rep]), s, boas[s.estacao], grade)
                  for rep in range(repeticoes)]
    return {"quadros": len(notas),
            "recuperado_pct": {n: round(100 * sum(x.get(n, False) for x in notas) / len(notas), 1)
                               for n in canal.niveis},
            "aceitos_errados": sum(x["errado"] for x in notas),
            "erro_mediano_do_tom": {"temperatura_c": _mediana(notas, "temperatura"),
                                    "vento_nos": _mediana(notas, "vento")}}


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
