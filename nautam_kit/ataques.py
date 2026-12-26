"""Seis tentativas de ataque que precisam ser recusadas. Tudo acontece na memória, com valores virtuais."""

from __future__ import annotations

import secrets
from typing import Callable, List, NamedTuple

from security import Dispositivo, ErroAutenticacao, Hub

from .enderecos import HUB, texto
from .loja import Loja
from .meio import MENSAGEM, Quadro

_HUB = texto(HUB)
_LEITURA = {"medidas": [{"nome": "hidratacao", "unidade": "/", "valor": 0.41}]}
_PESAGEM = {"medidas": [{"nome": "massa", "unidade": "kg", "valor": 0.012}]}


class Ataque(NamedTuple):
    nome: str
    recusado: bool
    motivo: str


def _tentar(nome: str, *passos: Callable[[], object]) -> Ataque:
    """O ataque só conta como recusado se todos os passos forem recusados."""
    motivos = []
    for passo in passos:
        try:
            passo()
        except ErroAutenticacao as erro:
            motivos.append(str(erro))
        else:
            return Ataque(nome, False, "ACEITO: a recusa esperada não aconteceu")
    return Ataque(nome, True, "; ".join(dict.fromkeys(motivos)))


def demonstrar() -> List[Ataque]:
    loja = Loja()
    for item in loja.plano.dispositivos:
        loja.autenticar(item.endereco)
    sensor, balanca, misturador = "3/5", "3/4", "5/3"
    ataques = []

    # 1. Quem escuta o meio guarda uma mensagem verdadeira e a envia de novo.
    loja.do_dispositivo(sensor, "leitura_pele", _LEITURA)
    capturada = loja.meio.historico[-1]

    def repetir() -> None:
        loja.meio.enviar(capturada)
        loja.receber(_HUB)
    ataques.append(_tentar("mensagem repetida", repetir))

    # 2. Um bit do conteúdo muda no caminho.
    def alterar() -> None:
        selada = bytearray(loja._no_dispositivo[sensor].selar(b'{"evento":"leitura_pele"}'))
        selada[20] ^= 1
        loja.meio.enviar(Quadro(sensor, _HUB, MENSAGEM, bytes(selada)))
        loja.receber(_HUB)
    ataques.append(_tentar("mensagem alterada", alterar))

    # 3. Um clone usa o endereço do sensor, mas não tem a chave dele.
    clone = Dispositivo(sensor, secrets.token_bytes(32), _HUB, loja.relogio)
    ataques.append(_tentar("dispositivo clonado com chave errada", lambda: loja.autenticar(sensor, clone)))

    # 4. O misturador é revogado: a sessão dele acaba e ele não se autentica mais.
    loja.revogar(misturador)
    ataques.append(_tentar("dispositivo revogado",
                           lambda: loja.do_dispositivo(misturador, "mistura", _LEITURA),
                           lambda: loja.autenticar(misturador)))

    # 5. Um hub falso, com outra chave mestra, tenta se passar pelo verdadeiro.
    falso = Hub(secrets.token_bytes(32), _HUB, loja.relogio)
    sombra = Dispositivo(sensor, falso.cadastrar(sensor), _HUB, loja.relogio)

    def conferir_sem_a_chave() -> None:      # o falso não consegue conferir a prova do sensor verdadeiro
        falso.conferir(sensor, loja.dispositivos[sensor].responder(falso.desafiar(sensor)))

    def confirmar_com_outra_chave() -> None:  # e a confirmação dele, bem formada, é recusada pelo sensor
        desafio = falso.desafiar(sensor)
        loja.dispositivos[sensor].responder(desafio)
        confirmacao, _ = falso.conferir(sensor, sombra.responder(desafio))
        loja.dispositivos[sensor].concluir(confirmacao)
    ataques.append(_tentar("hub falso", conferir_sem_a_chave, confirmar_com_outra_chave))
    loja.do_dispositivo(sensor, "leitura_pele", _LEITURA)   # a sessão verdadeira do sensor continua valendo

    # 6. Depois de nova autenticação, a sessão anterior não serve mais, de nenhum lado.
    antiga_no_dispositivo, antiga_no_hub = loja._no_dispositivo[balanca], loja._no_hub[balanca]
    guardada = antiga_no_dispositivo.selar(b'{"evento":"pesagem"}')
    loja.autenticar(balanca)

    def reusar() -> None:
        loja.meio.enviar(Quadro(balanca, _HUB, MENSAGEM, guardada))
        loja.receber(_HUB)
    ataques.append(_tentar("sessão antiga depois de nova autenticação", reusar,
                           lambda: antiga_no_hub.abrir(guardada),
                           lambda: antiga_no_dispositivo.selar(b'{"evento":"pesagem"}')))
    loja.do_dispositivo(balanca, "pesagem", _PESAGEM)      # a sessão nova segue funcionando
    return ataques


__all__ = ["Ataque", "demonstrar"]
