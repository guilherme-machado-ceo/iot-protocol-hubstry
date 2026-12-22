"""Versão 1 contra versão 2, com a mesma duração, energia, leituras e ruído.

    python3 -m nautam_elo.v2.comparar resultado-v2.json

A energia de cada quadro da versão 2 é ajustada para ser igual à do quadro da
versão 1 com a mesma leitura. A potência do ruído vem do quadro da versão 1.
Leituras reais; canal emulado em software (ruído branco gaussiano e relógio).
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
from typing import Dict, List

import numpy as np

from nautam_elo import formato as v1
from nautam_elo import modem as modem1
from nautam_elo.comparar import REPETICOES, avaliar, esticar, grades, onda_do_quadro
from nautam_elo.energia import MARGEM
from nautam_elo.experimentos import Alvo, alvos, diferenca_pareada, wilson
from nautam_elo.v2 import formato as fm
from nautam_elo.v2 import modem
from nautam_elo.v2.receber import interpretar
from nautam_elo.v2.transmitir import onda

VERSOES = {"v1": None, "v2": fm.Perfil(), "v2_com_tom": fm.Perfil(com_tom=True)}
SNRS_DB = [-14, -16, -18, -20, -22, -24, -26]
CANAIS = [(db, 1.0) for db in SNRS_DB] + [(db, r) for db in (-20,)
                                        for r in (0.99, 0.997, 1.003, 1.01)]
NIVEIS = ("inicio", "mensagem")
FOLGA_INICIO = 48   # 1 ms: o começo só conta se estiver no lugar certo


def quadro(versao: str, alvo: Alvo) -> np.ndarray:
    grade = grades()["harmonica"]
    s = grade.sensores[alvo.indice]
    referencia = onda_do_quadro(s, alvo.leitura, grade, 1.0)
    if versao == "v1":
        return referencia
    margem = np.zeros(MARGEM)
    nova = np.concatenate([margem, onda(s, alvo.leitura, VERSOES[versao]), margem])
    return nova * np.sqrt(np.sum(referencia ** 2) / np.sum(nova ** 2))


def _receber_v1(sinal: np.ndarray, alvo: Alvo) -> tuple:
    grade = grades()["harmonica"]
    inicios = modem1.localizar(sinal)
    nota = avaliar(sinal, grade.sensores[alvo.indice], alvo.leitura, grade)
    return (inicios[0] if inicios else None), nota.get("mensagem_integral", False), nota["errado"]


def _receber_v2(sinal: np.ndarray, alvo: Alvo, perfil: fm.Perfil) -> tuple:
    sensores = v1.carregar_plano()
    s = sensores[alvo.indice]
    achados = modem.localizar(sinal)
    if not achados:
        return None, False, False
    try:
        medida = modem.demodular(sinal, achados[0], perfil,
                                 (sensores[0].faixa[0], sensores[-1].faixa[1]))
        lida = interpretar(medida, sensores)
    except ValueError:
        return achados[0].inicio, False, False
    esperado = fm.Mensagem(s.razao, alvo.leitura["minuto_unix"],
                           int(alvo.leitura[s.grandeza.nome] - s.grandeza.minimo))
    certa = (fm.decodificar(medida["simbolos"]) == esperado
             and lida["valor"] == alvo.leitura[s.grandeza.nome])
    return achados[0].inicio, certa, not certa


def rodar(tarefa: tuple) -> tuple:
    versao, (db, relogio), repeticoes = tarefa
    notas: List[dict] = []
    for alvo in alvos():
        limpo, ref = quadro(versao, alvo), quadro("v1", alvo)
        if relogio != 1.0:
            limpo = esticar(limpo, relogio)
        desvio = np.sqrt(np.mean(ref ** 2) / 10 ** (db / 10))
        for rep in range(repeticoes):
            ruido = np.random.default_rng([alvo.indice, rep]).standard_normal(len(ref) + 960)
            sinal = limpo + desvio * ruido[:len(limpo)]
            inicio, certa, errada = (_receber_v1(sinal, alvo) if versao == "v1"
                                     else _receber_v2(sinal, alvo, VERSOES[versao]))
            no_lugar = inicio is not None and abs(inicio - MARGEM * relogio) <= FOLGA_INICIO
            notas.append({"sensor_id": alvo.indice, "inicio": bool(no_lugar),
                          "mensagem": bool(certa), "errada": bool(errada)})
    return (versao, db, relogio), notas


def _resumir(notas: List[dict]) -> dict:
    taxas = {n: wilson(sum(x[n] for x in notas), len(notas)) for n in NIVEIS}
    return {**taxas, "aceitas_erradas": sum(x["errada"] for x in notas)}


def _medidas(versao: str) -> dict:
    q = quadro(versao, alvos()[0])
    return {"segundos": round((len(q) - 2 * MARGEM) / v1.TAXA, 3),
            "energia": round(float(np.sum(q ** 2)) / v1.TAXA, 5)}


def _linha(por_versao: Dict[str, List[dict]]) -> dict:
    ganho = {v: diferenca_pareada(por_versao[v], por_versao["v1"], "mensagem")
             for v in ("v2", "v2_com_tom")}
    return {**{v: _resumir(ns) for v, ns in por_versao.items()}, "ganho_sobre_v1": ganho}


def comparar(repeticoes: int = REPETICOES) -> dict:
    with ProcessPoolExecutor() as fila:
        notas = dict(fila.map(rodar, product(VERSOES, CANAIS, [repeticoes])))
    return {"canal": "emulado em software", "leituras": "reais (NOAA, METAR)",
            "quadro": {v: _medidas(v) for v in VERSOES},
            "resultados": {f"{db} dB, relogio {100 * (r - 1):+.1f}%":
                           _linha({v: notas[v, db, r] for v in VERSOES}) for db, r in CANAIS}}


if __name__ == "__main__":
    texto = json.dumps(comparar(), ensure_ascii=False, indent=1)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(texto + "\n", encoding="utf-8")
    else:
        print(texto)
