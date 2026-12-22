"""Separa energia, duração, quantidade de bits e grade.

    python3 -m nautam_elo.experimentos resultado-experimentos.json

E0  configuração original, sem alteração;
E1  energia igual por símbolo: o tom de valor leva a energia de um símbolo de
    dados. E1a mantém os 200 ms e baixa a amplitude; E1b mantém a amplitude e
    encurta o tom para 40 ms (com ajuste fino para igualar a energia);
E2  energia igual por campo: tom de valor, endereço, horário e valor recebem a
    mesma energia. A soma dos quatro é a do quadro original;
E3  mesma informação e mesma energia: endereço e valor nos dados recebem, juntos,
    exatamente a energia do tom de valor. E3a usa os 5 símbolos do formato atual;
    E3b, um código compacto de 3 tons no lugar do tom de valor.

Critérios fixos:
* a energia é medida nas amostras (soma dos quadrados / taxa), quadro a quadro;
* a potência do ruído é definida uma vez, pela potência média do quadro E0 da
  mesma leitura e grade, e repetida em todas as condições;
* as duas grades recebem as mesmas leituras e a mesma sequência de ruído.

Leituras reais; canal emulado em software (ruído branco gaussiano).
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from itertools import product
from pathlib import Path
from statistics import NormalDist
from typing import Callable, Dict, List

import numpy as np

from nautam_elo import formato as fm
from nautam_elo import modem
from nautam_elo.comparar import (NIVEIS, REPETICOES, SIMBOLOS_ENDERECO, SIMBOLOS_HORARIO,
                                 SIMBOLOS_VALOR, avaliar, grades, leituras_reais,
                                 onda_do_quadro)
from nautam_elo.energia import (INICIO_DO_TOM, MARGEM, codigo_compacto, ler_compacto,
                                onda_compacta)

SNRS_DB = [-14, -16, -18, -20, -22]
MEDIDOS = NIVEIS + ("sensor_nos_dados", "valor_nos_dados", "endereco_e_valor_nos_dados")
GRANDEZAS = ("temperatura", "vento")
Z95 = NormalDist().inv_cdf(0.975)


# --- Quadro com energia controlada -------------------------------------------------

@dataclass
class Quadro:
    """Onda de um quadro e o lugar de cada componente, em amostras."""
    onda: np.ndarray
    dur_valor: float = fm.DUR_VALOR

    def trecho(self, componente: object) -> slice:
        ini = MARGEM + round(INICIO_DO_TOM * fm.TAXA)
        fim = ini + round(self.dur_valor * fm.TAXA)
        if componente == "tom":
            return slice(ini, fim)
        n = round(fm.DUR_SIMBOLO * fm.TAXA)
        return slice(fim + componente.start * n, fim + componente.stop * n)

    def energia(self, componente: object) -> float:
        return float(np.sum(self.onda[self.trecho(componente)] ** 2)) / fm.TAXA

    def fixar(self, componente: object, energia: float) -> None:
        self.onda[self.trecho(componente)] *= np.sqrt(energia / self.energia(componente))


SIMBOLOS = slice(0, fm.N_SIMBOLOS)
CAMPOS = ("tom", SIMBOLOS_ENDERECO, SIMBOLOS_HORARIO, SIMBOLOS_VALOR)
NOMES = {"tom_de_valor": "tom", "simbolo_medio": SIMBOLOS, "endereco": SIMBOLOS_ENDERECO,
         "horario": SIMBOLOS_HORARIO, "valor": SIMBOLOS_VALOR}


def energia_por_simbolo(q: Quadro) -> None:
    q.fixar("tom", q.energia(SIMBOLOS) / fm.N_SIMBOLOS)


def energia_por_campo(q: Quadro) -> None:
    alvo = sum(q.energia(c) for c in CAMPOS) / len(CAMPOS)
    for c in CAMPOS:
        q.fixar(c, alvo)


def energia_da_informacao(q: Quadro) -> None:
    ganho = np.sqrt(q.energia("tom") / (q.energia(SIMBOLOS_ENDERECO) + q.energia(SIMBOLOS_VALOR)))
    for c in (SIMBOLOS_ENDERECO, SIMBOLOS_VALOR):
        q.onda[q.trecho(c)] *= ganho


@dataclass(frozen=True)
class Condicao:
    ajustar: Callable[[Quadro], None] = field(default=lambda q: None)
    dur_valor: float = fm.DUR_VALOR
    compacto: bool = False


CONDICOES = {
    "E0_original": Condicao(),
    "E1a_por_simbolo_200_ms": Condicao(energia_por_simbolo),
    "E1b_por_simbolo_40_ms": Condicao(energia_por_simbolo, fm.DUR_SIMBOLO),
    "E2_por_campo": Condicao(energia_por_campo),
    "E3a_mesma_informacao_5_tons": Condicao(energia_da_informacao),
    "E3b_mesma_informacao_3_tons": Condicao(compacto=True),
}


# --- Execução ----------------------------------------------------------------------

@dataclass(frozen=True)
class Alvo:
    """Um sensor com leitura real, na posição que ocupa no plano."""
    indice: int
    leitura: dict


def _preparar(cond: Condicao, grade: modem.Grade, alvo: Alvo) -> Quadro:
    s = grade.sensores[alvo.indice]
    curta = modem.Grade(grade.sensores, grade.alfabeto, cond.dur_valor)
    q = Quadro(onda_do_quadro(s, alvo.leitura, curta, 1.0), cond.dur_valor)
    if cond.compacto:
        energia = q.energia("tom")
        codigo = codigo_compacto(alvo.indice, s, alvo.leitura[s.grandeza.nome])
        q.onda = onda_compacta(q.onda, codigo, grade)
        q.fixar("tom", energia)
    cond.ajustar(q)
    return q


def _avaliar(cond: Condicao, sinal: np.ndarray, grade: modem.Grade, alvo: Alvo) -> dict:
    s = grade.sensores[alvo.indice]
    if cond.compacto:
        codigo = codigo_compacto(alvo.indice, s, alvo.leitura[s.grandeza.nome])
        return {"codigo_compacto": ler_compacto(sinal, grade) == codigo}
    curta = modem.Grade(grade.sensores, grade.alfabeto, cond.dur_valor)
    nota = avaliar(sinal, s, alvo.leitura, curta)
    return {n: bool(nota.get(n, False)) for n in MEDIDOS} | {"aceito_errado": nota["errado"]}


def alvos() -> List[Alvo]:
    boas = leituras_reais()
    return [Alvo(i, boas[s.estacao]) for i, s in enumerate(fm.carregar_plano())
            if s.estacao in boas]


def rodar(tarefa: tuple) -> tuple:
    """Todos os quadros de uma condição, grade e nível de ruído."""
    nome, qual, db, repeticoes = tarefa
    cond, grade = CONDICOES[nome], grades()[qual]
    notas = []
    for alvo in alvos():
        s = grade.sensores[alvo.indice]
        original = _preparar(CONDICOES["E0_original"], grade, alvo).onda
        potencia = float(np.mean(original ** 2)) / 10 ** (db / 10)
        q = _preparar(cond, grade, alvo)
        for rep in range(repeticoes):
            ruido = np.random.default_rng([alvo.indice, rep]).standard_normal(len(original))
            sinal = q.onda + np.sqrt(potencia) * ruido[:len(q.onda)]
            notas.append({"sensor_id": alvo.indice, "grandeza": s.grandeza.nome,
                          **_avaliar(cond, sinal, grade, alvo)})
    return (nome, qual, db), notas


# --- Estatística -------------------------------------------------------------------

def wilson(certos: int, n: int) -> dict:
    """Proporção com intervalo de confiança de 95% (Wilson)."""
    if n == 0:
        return {"certos": 0, "n": 0, "pct": None, "ic95": None}
    p, z2 = certos / n, Z95 ** 2
    centro = (p + z2 / (2 * n)) / (1 + z2 / n)
    meia = Z95 * np.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return {"certos": certos, "n": n, "pct": round(100 * p, 1),
            "ic95": [round(100 * float(x), 1) for x in (centro - meia, centro + meia)]}


def diferenca_pareada(a: List[dict], b: List[dict], nivel: str) -> dict:
    """a - b em pontos percentuais, quadro a quadro, com IC de 95%.

    A variância é somada leitura a leitura. O intervalo cobre a variação do
    ruído para estas leituras, não a de outras leituras ou outros portos.
    """
    d = np.array([x[nivel] - float(y[nivel]) for x, y in zip(a, b)])
    ids = np.array([x["sensor_id"] for x in a])
    grupos = [d[ids == i] for i in np.unique(ids)]
    erro = np.sqrt(sum(len(g) * np.var(g, ddof=1) for g in grupos)) / len(d)
    m = float(d.mean())
    return {"pontos": round(100 * m, 1),
            "ic95": [round(100 * float(m + k * Z95 * erro), 1) for k in (-1, 1)]}


def _niveis(notas: List[dict]) -> List[str]:
    return [n for n in (*MEDIDOS, "codigo_compacto") if n in notas[0]]


def resumir(notas: List[dict]) -> dict:
    def taxas(grupo: List[dict]) -> dict:
        return {n: wilson(sum(x[n] for x in grupo), len(grupo)) for n in _niveis(notas)}
    return {"todas": taxas(notas), "aceitos_errados": sum(x.get("aceito_errado", False) for x in notas),
            **{g: taxas([x for x in notas if x["grandeza"] == g]) for g in GRANDEZAS}}


def quando_falha(notas: List[dict]) -> dict:
    """O que sobra quando a mensagem integral não é recuperada. Sem garantia."""
    parciais = [x for x in notas if not x["mensagem_integral"]]
    niveis = ("sensor", "valor", "horario")
    taxas = lambda grupo: {n: wilson(sum(x[n] for x in grupo), len(grupo)) for n in niveis}  # noqa: E731
    return {"todas": taxas(parciais),
            **{g: taxas([x for x in parciais if x["grandeza"] == g]) for g in GRANDEZAS}}


def energias() -> dict:
    """Energia medida nas amostras, relativa ao símbolo médio de E0 na mesma grade."""
    saida: dict = {}
    for nome, qual in product(CONDICOES, grades()):
        grade, medidas = grades()[qual], []
        for alvo in alvos():
            ref = _preparar(CONDICOES["E0_original"], grade, alvo).energia(SIMBOLOS) / fm.N_SIMBOLOS
            q = _preparar(CONDICOES[nome], grade, alvo)
            linha = {n: q.energia(c) / ref for n, c in NOMES.items()}
            linha["simbolo_medio"] /= fm.N_SIMBOLOS
            linha["quadro_inteiro"] = float(np.sum(q.onda ** 2)) / fm.TAXA / ref
            medidas.append(linha)
        saida.setdefault(nome, {"dur_tom_ms": round(1000 * CONDICOES[nome].dur_valor)})[qual] = {
            n: round(float(np.mean([m[n] for m in medidas])), 3) for n in medidas[0]}
    return saida


def medir(repeticoes: int = REPETICOES) -> dict:
    tarefas = list(product(CONDICOES, grades(), SNRS_DB, [repeticoes]))
    with ProcessPoolExecutor() as fila:
        notas = dict(fila.map(rodar, tarefas))
    res: dict = {"canal": "emulado em software", "leituras": "reais (NOAA, METAR)",
                 "ruido": "potencia fixa, definida pelo quadro E0 da mesma leitura e grade",
                 "energia_relativa_ao_simbolo": energias(), "condicoes": {}, "quando_falha_E0": {}}
    for nome, db in product(CONDICOES, SNRS_DB):
        h, u = notas[nome, "harmonica", db], notas[nome, "uniforme", db]
        res["condicoes"].setdefault(nome, {})[f"{db} dB"] = {
            "harmonica": resumir(h), "uniforme": resumir(u),
            "harmonica_menos_uniforme": {n: diferenca_pareada(h, u, n) for n in _niveis(h)}}
    for db in SNRS_DB:
        res["quando_falha_E0"][f"{db} dB"] = {
            g: quando_falha(notas["E0_original", g, db]) for g in grades()}
    res["tom_menos_dados_harmonica_e_uniforme"] = _tom_contra_dados(notas)
    return res


def _tom_contra_dados(notas: Dict[tuple, List[dict]]) -> dict:
    """Mesma informação e energia. No tom, o valor aceita erro de 1; nos dados é exato."""
    saida: dict = {}
    for qual, db in product(grades(), SNRS_DB):
        cinco, tres = notas["E3a_mesma_informacao_5_tons", qual, db], notas["E3b_mesma_informacao_3_tons", qual, db]
        juntos = [{**a, **b} for a, b in zip(cinco, tres)]
        def contra(nivel: str) -> dict:
            return diferenca_pareada([{**x, "x": x["valor"]} for x in juntos],
                                     [{**x, "x": x[nivel]} for x in juntos], "x")
        saida.setdefault(qual, {})[f"{db} dB"] = {
            "contra_5_tons": contra("endereco_e_valor_nos_dados"), "contra_3_tons": contra("codigo_compacto")}
    return saida


if __name__ == "__main__":
    texto = json.dumps(medir(), ensure_ascii=False, indent=1)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(texto + "\n", encoding="utf-8")
    else:
        print(texto)
