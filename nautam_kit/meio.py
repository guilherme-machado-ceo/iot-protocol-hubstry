"""Meio de transporte: por onde os bytes passam entre hub e dispositivos.

A loja só conhece duas operações, enviar e receber. Aqui o meio é a memória do
próprio programa. Para trocar por arquivo, rede ou áudio, basta outra classe com
as mesmas duas operações; nada mais muda.
"""

from __future__ import annotations

from collections import deque
from typing import Deque, Dict, List, NamedTuple, Protocol

DESAFIO, RESPOSTA, CONFIRMACAO = "desafio", "resposta", "confirmacao"
PRONTO, MENSAGEM = "pronto", "mensagem"


class Quadro(NamedTuple):
    origem: str      # endereço de quem envia
    destino: str     # endereço de quem recebe
    tipo: str        # desafio, resposta, confirmacao, pronto ou mensagem
    dados: bytes


class Meio(Protocol):
    def enviar(self, quadro: Quadro) -> None: ...

    def receber(self, destino: str) -> Quadro: ...


class MeioMemoria:
    """Uma fila por destino. Guarda também tudo o que passou, como faria quem escuta o meio."""

    def __init__(self) -> None:
        self._filas: Dict[str, Deque[Quadro]] = {}
        self.historico: List[Quadro] = []

    def enviar(self, quadro: Quadro) -> None:
        self.historico.append(quadro)
        self._filas.setdefault(quadro.destino, deque()).append(quadro)

    def receber(self, destino: str) -> Quadro:
        fila = self._filas.get(destino)
        if not fila:
            raise LookupError(f"nada a receber em {destino}")
        return fila.popleft()


__all__ = ["CONFIRMACAO", "DESAFIO", "MENSAGEM", "Meio", "MeioMemoria", "PRONTO", "Quadro", "RESPOSTA"]
