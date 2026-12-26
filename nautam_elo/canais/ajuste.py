"""Ajuste do receptor suave: variantes comparadas nas salas, ruídos e sementes de AJUSTE.

    python3 -m nautam_elo.canais.ajuste resultado-ajuste.json

Nenhum quadro daqui entra na avaliação (escada.py): as repetições começam em 1000
e os arquivos são os do conjunto "ajuste" de bancos.json. Para cada quadro, conta
se o receptor atual lê a mensagem e, quando não lê, se cada variante das
tentativas extras a recupera. A variante escolhida é a que está em
v2/receber_suave.py; as outras mudam só as constantes dele, e só aqui.
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from itertools import combinations, product
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

import numpy as np

from nautam_elo import formato as v1
from nautam_elo.canais import escada
from nautam_elo.canais.escada import Canal
from nautam_elo.experimentos import alvos
from nautam_elo.v2 import formato as fm
from nautam_elo.v2 import modem
from nautam_elo.v2 import receber_suave as rs

REPETICOES = range(1000, 1005)                        # 5 x 18 leituras = 90 quadros por célula
CONDICOES = [
    (Canal(0, "C0 ruído gaussiano", {"v2": (-20.0, -21.0, -22.0, -23.0)}), REPETICOES),
    (Canal(2, "C1 relógio +1%", {"v2": (-21.0, -22.0, -23.0)}, relogios=(1.01,)), REPETICOES),
    (Canal(3, "C2 eco 0,3 s", {"v2": (None, -14.0)}, rt60=0.3), REPETICOES),
    (Canal(4, "C2 eco 0,6 s", {"v2": (None, -14.0, -18.0)}, rt60=0.6), REPETICOES),
    (Canal(5, "C2 eco 1,2 s", {"v2": (None, -14.0)}, rt60=1.2), REPETICOES),
    (Canal(6, "C3 salas medidas", {"v2": (None, -10.0, -18.0)}, sala=True), range(1000, 1008)),
    (Canal(7, "C4 ruído gravado", {"v2": (-6.0, -10.0, -14.0, -18.0, -22.0)}, ruido_gravado=True), range(1000, 1006)),
    (Canal(9, "C5 Opus 16 kbit/s", {"v2": (-13.0, -15.0, -17.0)}, kbps=16), REPETICOES),
    (Canal(10, "C5 Opus 32 kbit/s", {"v2": (-17.0, -19.0, -21.0)}, kbps=32), REPETICOES),
    (Canal(11, "C6 relógio, sala e ruído gravado", {"v2": (None, -10.0, -20.0)}, relogios=(1.003, 1.01), sala=True,
           ruido_gravado=True), range(1000, 1008)),
]

# nome -> (símbolos que podem trocar, símbolos apagáveis, eco máximo, relógio medido no quadro inteiro?)
ESCOLHIDA = "4 trocas, 3 apagáveis (escolhida)"
VARIANTES = {
    "só relógio e eco, sem troca": (0, 0, rs.ECO_MAXIMO, True),
    "2 trocas": (2, 0, rs.ECO_MAXIMO, True),
    "3 trocas, 2 apagáveis": (3, 2, rs.ECO_MAXIMO, True),
    ESCOLHIDA: (rs.TROCAS, rs.APAGAVEIS, rs.ECO_MAXIMO, True),
    "5 trocas, 4 apagáveis": (5, 4, rs.ECO_MAXIMO, True),
    "6 trocas, 4 apagáveis": (6, 4, rs.ECO_MAXIMO, True),
    "escolhida, sem desconto do eco": (rs.TROCAS, rs.APAGAVEIS, 0.0, True),
    "escolhida, relógio só pelo piloto": (rs.TROCAS, rs.APAGAVEIS, rs.ECO_MAXIMO, False),
}


def _tentativas(trocas: int, apagaveis: int) -> int:
    return 2 ** trocas + len(list(combinations(range(apagaveis), 2)))


@contextmanager
def _constantes(trocas: int, apagaveis: int, eco: float) -> Iterator[None]:
    """O receptor suave com as constantes de uma variante, só dentro do bloco."""
    guardado = rs._TROCAS, rs._APAGADOS, rs.ECO_MAXIMO
    rs._TROCAS = [c for n in range(trocas + 1) for c in combinations(range(trocas), n)]
    rs._APAGADOS, rs.ECO_MAXIMO = list(combinations(range(apagaveis), 2)), eco
    try:
        yield
    finally:
        rs._TROCAS, rs._APAGADOS, rs.ECO_MAXIMO = guardado


def _recupera(recusados: List[list], variante: tuple, esperada: fm.Mensagem) -> tuple:
    """(leu certo, leu errado) com as constantes da variante, nos inícios que o receptor atual recusou."""
    *constantes, quadro_inteiro = variante
    agora = esperada.minuto_unix + escada.ATRASO_MIN
    with _constantes(*constantes):
        tentativas = [rs.decidir(rs.simbolos(e[0 if quadro_inteiro else 1]), VALIDOS, agora) for e in recusados]
    aceitas = [palavras[0] for palavras, aceita in tentativas if aceita[0]]
    if not aceitas:
        return False, False
    certa = fm.decodificar([int(s) for s in aceitas[0]]) == esperada
    return certa, not certa


SENSORES = v1.carregar_plano()
VALIDOS = rs.enderecos_validos(SENSORES)


def _energias(audio: np.ndarray, achado: modem.Achado) -> Optional[Tuple[list, List[np.ndarray]]]:
    """Os símbolos do receptor atual e as energias com o relógio do quadro inteiro e com o do piloto."""
    try:
        medida = modem.demodular(audio, achado, escada.PERFIL, (SENSORES[0].faixa[0], SENSORES[-1].faixa[1]))
        relogios = rs.relogio(audio, achado, escada.PERFIL), v1.F0 / medida["piloto_hz"]
        return medida["simbolos"], [rs.energias(audio, achado.inicio, r, escada.PERFIL) for r in relogios]
    except ValueError:
        return None                                   # quadro cortado


def _escutar(audio: np.ndarray, esperada: fm.Mensagem) -> Tuple[bool, List[list]]:
    """Se o receptor atual lê a mensagem, e as energias de cada início que ele recusou."""
    medidas = [m for m in (_energias(audio, a) for a in modem.localizar(audio)) if m]
    lidas = [escada._lida(simbolos, SENSORES) for simbolos, _ in medidas]
    return esperada in lidas, [energias for (_, energias), lida in zip(medidas, lidas) if lida is None]


def _contar(conta: dict, audio: np.ndarray, esperada: fm.Mensagem) -> None:
    lida, recusados = _escutar(audio, esperada)
    conta["quadros"] += 1
    conta["atual"] += lida
    for nome, variante in VARIANTES.items():
        certa, errada = (True, False) if lida else _recupera(recusados, variante, esperada)
        conta[nome][0] += certa
        conta[nome][1] += errada


def rodar(tarefa: tuple) -> tuple:
    c, repeticoes = tarefa
    contas: Dict[str, dict] = {escada._nome(db): {"quadros": 0, "atual": 0, **{v: [0, 0] for v in VARIANTES}}
                               for db in c.snrs["v2"]}
    for alvo, rep in product(alvos(), repeticoes):
        x = escada.preparar(c, "v2", escada.Quadro(alvo, rep, "ajuste"))
        for db in c.snrs["v2"]:
            _contar(contas[escada._nome(db)], escada.chegar(c, x, db), escada.mensagem_de(alvo))
    return c.nome, contas


def _somar(celulas: List[dict]) -> dict:
    def soma(chave: str, i: Optional[int] = None) -> int:
        return sum(x[chave] if i is None else x[chave][i] for x in celulas)
    return {"quadros": soma("quadros"), "atual": soma("atual"), **{v: [soma(v, 0), soma(v, 1)] for v in VARIANTES}}


def medir() -> dict:
    with ProcessPoolExecutor() as fila:
        canais = dict(fila.map(rodar, CONDICOES))
    celulas = [x for c in canais.values() for x in c.values()]
    return {"conjunto": "ajuste", "repeticoes_a_partir_de": REPETICOES.start,
            "colunas": "por variante: [mensagens certas, erradas aceitas]",
            "tentativas_extras": {v: _tentativas(*x[:2]) for v, x in VARIANTES.items()},
            "escolhida": ESCOLHIDA, "total": _somar(celulas), "canais": canais}


if __name__ == "__main__":
    texto = json.dumps(medir(), ensure_ascii=False, indent=1)
    Path(sys.argv[1]).write_text(texto + "\n", encoding="utf-8") if len(sys.argv) > 1 else print(texto)
