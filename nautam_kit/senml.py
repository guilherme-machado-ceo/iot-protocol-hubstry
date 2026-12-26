"""Saída em SenML (Sensor Measurement Lists, listas de medições de sensores), RFC 8428, em JSON (texto estruturado).

Pontos conferidos na RFC (documento de norma técnica da internet) 8428:

* seção 4.5.1: o nome completo (nome base + nome) só usa letras, algarismos e
  "-", ":", ".", "/", "_", e começa por letra ou algarismo;
* seção 12.1: só entram unidades do registro, e nenhuma das marcadas como não
  recomendadas (por isso massa em "kg", e não em "g", e razão em "/", e não em "%");
* seção 4: os campos base ("bn", nome base; "bt", instante base) valem para o
  registro em que aparecem e para os seguintes;
* seção 4.5.3: instantes a partir de 2**28 são absolutos, em segundos Unix.

O nome é https://hubstry.dev/nautam/virtual/h16/<a>/<b>/<medida>. O trecho
"virtual" declara, no próprio nome, que os valores são de exemplo.
"""

from __future__ import annotations

import re
from typing import List

from .enderecos import razao

NOME_BASE = "https://hubstry.dev/nautam/virtual/h16/"
UNIDADES = frozenset(
    "m kg s A K cd mol Hz rad sr N Pa J W C V F Ohm S Wb T H Cel lm lx Bq Gy Sv kat m2 m3 m/s m/s2 m3/s W/m2 "
    "cd/m2 bit bit/s lat lon pH dB dBW count / %RH %EL EL 1/s S/m".split())
_NOME = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-:./_]*")
ABSOLUTO = 2 ** 28


def para_senml(eventos: List[dict], inicio: int) -> List[dict]:
    """Um registro SenML por medida, em ordem de tempo. `inicio` é o instante base, em segundos Unix."""
    if inicio < ABSOLUTO:
        raise ValueError("o instante base precisa ser absoluto (a partir de 2**28 segundos Unix)")
    pacote: List[dict] = []
    for evento in sorted(eventos, key=lambda e: e["t"]):
        razao(evento["endereco"])
        for medida in evento["medidas"]:
            registro = {"n": f"{evento['endereco']}/{medida['nome']}"}
            if not _NOME.fullmatch(NOME_BASE + registro["n"]):
                raise ValueError(f"nome fora dos caracteres da RFC 8428: {registro['n']}")
            if "texto" in medida:
                registro["vs"] = str(medida["texto"])
            else:
                if medida["unidade"] not in UNIDADES:
                    raise ValueError(f"unidade fora do registro da RFC 8428: {medida['unidade']}")
                registro.update(u=medida["unidade"], v=medida["valor"])
            registro["t"] = evento["t"]
            pacote.append(registro)
    if pacote:
        pacote[0] = {"bn": NOME_BASE, "bt": inicio, **pacote[0]}
    return pacote


__all__ = ["NOME_BASE", "UNIDADES", "para_senml"]
