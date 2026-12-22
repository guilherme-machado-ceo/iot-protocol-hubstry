"""Árvore harmônica: as 159 razões do H16 organizadas pela árvore de Stern-Brocot.

Cada razão a/b tem um único caminho até a raiz 1/1. Tudo o que descende de uma
razão ocupa uma faixa contínua de frequências, que aqui se chama "galho".
A árvore é matemática conhecida (século XIX), não uma invenção do Nautam.
"""

from __future__ import annotations

from fractions import Fraction
from typing import Dict, Optional, Tuple

N = 16
Par = Tuple[int, int]


def _percorrer() -> Dict[Fraction, Tuple[str, Par, Par]]:
    nos: Dict[Fraction, Tuple[str, Par, Par]] = {}
    pilha = [("", (0, 1), (1, 0))]
    while pilha:
        caminho, esq, dir_ = pilha.pop()
        meio = (esq[0] + dir_[0], esq[1] + dir_[1])
        if max(meio) > N:
            continue
        nos[Fraction(*meio)] = (caminho, esq, dir_)
        pilha.append((caminho + "E", esq, meio))
        pilha.append((caminho + "D", meio, dir_))
    return nos


NOS = _percorrer()


def caminho(razao: Fraction) -> str:
    """Caminho da raiz até a razão: E = esquerda (grave), D = direita (aguda)."""
    return NOS[razao][0]


def galho(razao: Fraction) -> Tuple[Fraction, Optional[Fraction]]:
    """Limites (abertos) da faixa ocupada pela razão e seus descendentes."""
    _, esq, dir_ = NOS[razao]
    return Fraction(*esq), (Fraction(*dir_) if dir_[1] else None)


def descende(razao: Fraction, ancestral: Fraction) -> bool:
    return caminho(razao).startswith(caminho(ancestral))
