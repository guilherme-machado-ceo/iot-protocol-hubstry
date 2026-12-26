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
from itertools import combinations
from pathlib import Path
from typing import Dict, List

from nautam_elo import formato as v1
from nautam_elo.canais import escada
from nautam_elo.canais.escada import Canal
from nautam_elo.experimentos import alvos
from nautam_elo.v2 import formato as fm
from nautam_elo.v2 import modem
from nautam_elo.v2 import receber_suave as rs
from nautam_elo.v2.receber import interpretar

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


def _recupera(recusados: List[list], variante: tuple, esperada: fm.Mensagem, agora: int) -> tuple:
    """(leu certo, leu errado) com as constantes da variante, nos inícios que o receptor atual recusou."""
    trocas, apagaveis, eco, quadro_inteiro = variante
    guardado = rs._TROCAS, rs._APAGADOS, rs.ECO_MAXIMO
    rs._TROCAS = [c for n in range(trocas + 1) for c in combinations(range(trocas), n)]
    rs._APAGADOS, rs.ECO_MAXIMO = list(combinations(range(apagaveis), 2)), eco
    try:
        for energias in recusados:
            primeira, segunda, ordem = rs.simbolos(energias[0 if quadro_inteiro else 1])
            palavras, aceita = rs.decidir(primeira[None], segunda[None], ordem[None], VALIDOS, agora)
            if aceita[0]:
                certa = fm.decodificar([int(s) for s in palavras[0]]) == esperada
                return certa, not certa
        return False, False
    finally:
        rs._TROCAS, rs._APAGADOS, rs.ECO_MAXIMO = guardado


SENSORES = v1.carregar_plano()
VALIDOS = rs.enderecos_validos(SENSORES)


def rodar(tarefa: tuple) -> tuple:
    c, repeticoes = tarefa
    contas: Dict[str, dict] = {escada._nome(db): {"quadros": 0, "atual": 0, **{v: [0, 0] for v in VARIANTES}}
                               for db in c.snrs["v2"]}
    for alvo in alvos():
        s = SENSORES[alvo.indice]
        esperada = fm.Mensagem(s.razao, alvo.leitura["minuto_unix"], int(alvo.leitura[s.grandeza.nome] - s.grandeza.minimo))
        agora = alvo.leitura["minuto_unix"] + 30
        for rep in repeticoes:
            sinal, ruido, potencia, _, _ = escada.preparar(c, "v2", alvo, rep, "ajuste")
            for db in c.snrs["v2"]:
                audio, conta = escada.chegar(c, sinal, ruido, potencia, db), contas[escada._nome(db)]
                conta["quadros"] += 1
                lida, recusados = False, []
                for a in modem.localizar(audio):
                    try:
                        medida = modem.demodular(audio, a, escada.PERFIL, (SENSORES[0].faixa[0], SENSORES[-1].faixa[1]))
                    except ValueError:
                        continue
                    try:
                        interpretar(medida, SENSORES)
                        lida = lida or fm.decodificar(medida["simbolos"]) == esperada
                    except ValueError:
                        try:
                            relogios = rs.relogio(audio, a, escada.PERFIL), v1.F0 / medida["piloto_hz"]
                            recusados.append([rs.energias(audio, a.inicio, r, escada.PERFIL) for r in relogios])
                        except ValueError:
                            pass                          # quadro cortado em um dos relógios
                conta["atual"] += lida
                for nome, variante in VARIANTES.items():
                    certa, errada = (True, False) if lida else _recupera(recusados, variante, esperada, agora)
                    conta[nome][0] += certa
                    conta[nome][1] += errada
    return c.nome, contas


def medir() -> dict:
    with ProcessPoolExecutor() as fila:
        canais = dict(fila.map(rodar, CONDICOES))
    celulas = [x for c in canais.values() for x in c.values()]
    total = {"quadros": sum(x["quadros"] for x in celulas), "atual": sum(x["atual"] for x in celulas),
             **{v: [sum(x[v][0] for x in celulas), sum(x[v][1] for x in celulas)] for v in VARIANTES}}
    return {"conjunto": "ajuste", "repeticoes_a_partir_de": REPETICOES.start,
            "colunas": "por variante: [mensagens certas, erradas aceitas]",
            "tentativas_extras": {v: _tentativas(*x[:2]) for v, x in VARIANTES.items()},
            "escolhida": ESCOLHIDA, "total": total, "canais": canais}


if __name__ == "__main__":
    texto = json.dumps(medir(), ensure_ascii=False, indent=1)
    Path(sys.argv[1]).write_text(texto + "\n", encoding="utf-8") if len(sys.argv) > 1 else print(texto)
