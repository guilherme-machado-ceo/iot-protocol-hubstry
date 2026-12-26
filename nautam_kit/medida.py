"""Dois resultados que não se misturam: quantos endereços cabem, e quanto tempo esta máquina leva.

O primeiro é matemática: uma contagem, igual em qualquer lugar. O segundo é uma
medida desta execução, nesta máquina, com transporte em memória. Ele não diz
nada sobre rádio, rede, alcance ou comportamento em campo.
"""

from __future__ import annotations

import math
import os
import platform
import statistics
import time
from typing import Dict, List, Optional

from nautam_elo.arvore import NOS, descende

from .enderecos import Plano, carregar_plano, plano_para
from .loja import Loja

RESSALVA = ("Medida desta máquina, com transporte em memória: sem rede, sem rádio e sem aparelho. "
            "Não indica desempenho em campo.")
_MEDIDA = {"medidas": [{"nome": "hidratacao", "unidade": "/", "valor": 0.41}]}


def capacidade(plano: Optional[Plano] = None) -> dict:
    """Capacidade matemática, por enumeração. Não depende de máquina nem de tempo."""
    plano = plano or carregar_plano()
    por_papel = plano.capacidade()
    return {"por_papel": por_papel, "total": sum(por_papel.values()),
            "no_galho": {p: sum(descende(r, raiz) for r in NOS) for p, raiz in plano.papeis.items()},
            "estacoes_completas": len(plano.estacoes_completas())}


def _resumir(nanos: List[int]) -> Dict[str, float]:
    ordenado = sorted(nanos)
    p95 = ordenado[math.ceil(0.95 * len(ordenado)) - 1]
    return {"amostras": len(ordenado), "mediana_us": round(statistics.median(ordenado) / 1000, 1),
            "p95_us": round(p95 / 1000, 1)}


def ambiente() -> dict:
    return {"sistema": platform.platform(), "maquina": platform.machine(), "nucleos": os.cpu_count(),
            "python": f"{platform.python_implementation()} {platform.python_version()}"}


def medir(n: int, rodadas: int = 20) -> dict:
    """Autentica n dispositivos e troca `rodadas` mensagens com cada um. Recusa n acima da capacidade."""
    if n < 1:
        raise ValueError("informe ao menos 1 dispositivo")
    loja = Loja(plano_para(n))          # levanta ErroPlano se n não couber
    autenticacoes, mensagens = [], []
    for item in loja.plano.dispositivos:
        t0 = time.perf_counter_ns()
        loja.autenticar(item.endereco)
        autenticacoes.append(time.perf_counter_ns() - t0)
    for _ in range(rodadas):
        for item in loja.plano.dispositivos:
            t0 = time.perf_counter_ns()
            loja.do_dispositivo(item.endereco, "medida", _MEDIDA)
            mensagens.append(time.perf_counter_ns() - t0)
    return {"dispositivos": n, "autenticacao": _resumir(autenticacoes), "mensagem": _resumir(mensagens),
            "o_que_foi_medido": {"autenticacao": "desafio, resposta, confirmação e pronto, com registro na trilha",
                                 "mensagem": "selar, levar pelo meio, abrir e registrar na trilha"},
            "ambiente": ambiente(), "ressalva": RESSALVA}


__all__ = ["RESSALVA", "ambiente", "capacidade", "medir"]
