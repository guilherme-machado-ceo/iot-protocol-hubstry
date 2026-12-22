"""Compara o que o transmissor declarou com o que o receptor recuperou.

    python3 -m nautam_elo.conferir enviado.json recebido.json
"""

import json
import sys
from datetime import datetime


def diferencas(enviado: dict, recebido: dict) -> list:
    saiu = {(e, g, v["minuto_unix"], v[g])
            for e, v in enviado["transmitidas"].items() for g in ("temperatura", "vento")}
    lista = [(x["estacao"], x["grandeza"],
              int(datetime.fromisoformat(x["observado_em"]).timestamp()) // 60, x["valor"])
             for x in recebido["leituras"]]
    return sorted(saiu ^ set(lista)) + [x for x in set(lista) if lista.count(x) > 1]


if __name__ == "__main__":
    a, b = (json.load(open(c, encoding="utf-8")) for c in sys.argv[1:3])
    ruins = diferencas(a, b)
    if ruins or b["rejeitados"] or not b["leituras"]:
        print(f"::error::o recebido difere do enviado: {ruins} {b['rejeitados']}")
        raise SystemExit(1)
    portos = sorted({x["porto"] for x in b["leituras"]})
    print(f"::notice::{len(b['leituras'])} leituras {a['origem']} de {len(portos)} portos "
          f"recuperadas só pelo áudio: {', '.join(portos)}. "
          f"Fora por falta de dado recente: {len(a['nao_transmitidas'])}.")
