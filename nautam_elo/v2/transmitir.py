"""Transmissor da versão 2: usa as leituras que a versão 1 já buscou e validou.

    python3 -m nautam_elo.transmitir sinal.wav > enviado.json
    python3 -m nautam_elo.v2.transmitir enviado.json sinal-v2.wav [--com-tom]
"""

from __future__ import annotations

import json
import sys
from typing import Dict

import numpy as np

from nautam_elo import formato as v1
from nautam_elo.transmitir import gravar_wav
from nautam_elo.v2 import formato as fm
from nautam_elo.v2 import modem


def onda(sensor: v1.Sensor, leitura: dict, perfil: fm.Perfil) -> np.ndarray:
    valor = leitura[sensor.grandeza.nome]
    razao_valor = v1.valor_para_razao(sensor, valor)  # recusa valor fora da faixa
    m = fm.Mensagem(sensor.razao, leitura["minuto_unix"], int(valor - sensor.grandeza.minimo))
    return modem.modular(m, razao_valor, perfil)


def montar(boas: Dict[str, dict], perfil: fm.Perfil = fm.Perfil()) -> np.ndarray:
    silencio = np.zeros(int(v1.DUR_ENTRE_QUADROS * v1.TAXA))
    partes = [silencio]
    for s in v1.carregar_plano():
        if s.estacao in boas:
            partes += [onda(s, boas[s.estacao], perfil), silencio]
    return np.concatenate(partes)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--com-tom"]
    if len(args) != 2:
        raise SystemExit("uso: python3 -m nautam_elo.v2.transmitir enviado.json sinal.wav [--com-tom]")
    with open(args[0], encoding="utf-8") as arq:
        boas = json.load(arq)["transmitidas"]
    gravar_wav(args[1], montar(boas, fm.Perfil("--com-tom" in sys.argv)))
