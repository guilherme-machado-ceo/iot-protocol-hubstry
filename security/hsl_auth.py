"""HSL: autenticação desafio-resposta e mensagens íntegras entre hub e dispositivo.

    1. hub -> dispositivo   desafio   (época, número aleatório do hub)
    2. dispositivo -> hub   resposta  (número aleatório do dispositivo, prova)
    3. hub -> dispositivo   confirmação

As provas são HMAC-SHA-256 com chaves derivadas por HKDF. Depois da troca, cada
lado tem uma sessão com uma chave por sentido.

O que protege contra repetição não é o HMAC, e sim o estado guardado: cada
desafio vale uma vez e por poucos segundos, e cada mensagem traz um contador que
só pode crescer.

Limites: não há cifra (o conteúdo é autêntico, não secreto) nem mecanismo
pós-quântico. O estado fica na memória do hub; se ele reinicia, desafios e
sessões anteriores deixam de valer. Experimental, sem análise independente.

Cada lado aceita só a sessão mais recente. Rotação e revogação valem no hub no
mesmo instante, mas o dispositivo não é avisado: ele segue selando na sessão
antiga, e o hub recusa. Do lado dele, a sessão acaba na próxima autenticação, no
vencimento ou por encerrar().
"""

from __future__ import annotations

import hmac
import secrets
import struct
import time
from dataclasses import dataclass
from typing import Callable, Dict, NamedTuple, Optional, Tuple

from .key_rotation import chave_da_epoca, chave_do_dispositivo, exigir_chave, hkdf, juntar

VERSAO = 1
TAM_ALEATORIO = 16
TAM_PROVA = 32
TAM_ETIQUETA = 16
VALIDADE_DESAFIO_S = 30.0
VALIDADE_SESSAO_S = 3600.0
MAX_DESAFIOS = 1024
MAX_ID = 32

_DESAFIO = struct.Struct(f">BI{TAM_ALEATORIO}s")
_RESPOSTA = struct.Struct(f">B{TAM_ALEATORIO}s{TAM_ALEATORIO}s{TAM_PROVA}s")
_CABECALHO = struct.Struct(">B8sBQ")      # versão, sessão, sentido, contador
_HUB, _DISPOSITIVO = 0, 1


class ErroAutenticacao(Exception):
    """Prova, mensagem ou estado recusado."""


def _hmac(chave: bytes, *campos: bytes) -> bytes:
    return hmac.digest(chave, juntar(*campos), "sha256")


def _identificador(nome: str) -> bytes:
    dado = nome.encode()
    if not 0 < len(dado) <= MAX_ID:
        raise ValueError(f"identificador precisa ter de 1 a {MAX_ID} bytes")
    return dado


def _abrir(formato: struct.Struct, dado: bytes) -> tuple:
    if len(dado) != formato.size or dado[0] != VERSAO:
        raise ErroAutenticacao("formato ou versão desconhecida")
    return formato.unpack(dado)[1:]


class Sessao:
    """Mensagens autenticadas, com uma chave por sentido e contador crescente."""

    def __init__(self, base: bytes, epoca: int, transcricao: bytes, lado: int, expira: Callable[[], bool]):
        raiz = hkdf(chave_da_epoca(base, "sessao", epoca), sal=transcricao, contexto=b"nautam/v1/raiz")
        self.identificador = hkdf(raiz, contexto=b"nautam/v1/identificador", tamanho=8)
        self._chaves = [hkdf(raiz, contexto=juntar(b"nautam/v1/mensagem", bytes([s]))) for s in (_HUB, _DISPOSITIVO)]
        self._lado = lado
        self._expira = expira
        self._enviadas = 0
        self._recebida = 0

    def _exigir_valida(self) -> None:
        if self._expira():
            raise ErroAutenticacao("sessão encerrada")

    def _etiqueta(self, sentido: int, cabecalho: bytes, conteudo: bytes) -> bytes:
        return _hmac(self._chaves[sentido], cabecalho, conteudo)[:TAM_ETIQUETA]

    def selar(self, conteudo: bytes) -> bytes:
        self._exigir_valida()
        if len(conteudo) > 0xFFFF:
            raise ValueError("conteúdo acima de 65.535 bytes")
        self._enviadas += 1
        cabecalho = _CABECALHO.pack(VERSAO, self.identificador, self._lado, self._enviadas)
        return cabecalho + conteudo + self._etiqueta(self._lado, cabecalho, conteudo)

    def abrir(self, mensagem: bytes) -> bytes:
        """Devolve o conteúdo, ou recusa mensagem alterada, repetida, antiga ou de outra sessão."""
        self._exigir_valida()
        if not _CABECALHO.size + TAM_ETIQUETA <= len(mensagem) <= _CABECALHO.size + TAM_ETIQUETA + 0xFFFF:
            raise ErroAutenticacao("tamanho de mensagem inválido")
        cabecalho, conteudo = mensagem[:_CABECALHO.size], mensagem[_CABECALHO.size:-TAM_ETIQUETA]
        versao, identificador, sentido, contador = _CABECALHO.unpack(cabecalho)
        if (versao, identificador, sentido) != (VERSAO, self.identificador, 1 - self._lado):
            raise ErroAutenticacao("mensagem de outra sessão ou sentido")
        if not hmac.compare_digest(mensagem[-TAM_ETIQUETA:], self._etiqueta(sentido, cabecalho, conteudo)):
            raise ErroAutenticacao("mensagem alterada")
        # Só depois de conferir a etiqueta: mensagem forjada não mexe no contador.
        if contador <= self._recebida:
            raise ErroAutenticacao("mensagem repetida ou fora de ordem")
        self._recebida = contador
        return conteudo


class _Pendente(NamedTuple):
    dispositivo: str
    epoca: int
    limite: float


@dataclass
class _Registro:
    epoca: int = 1
    sessao_atual: Optional[object] = None


class Hub:
    """Guarda a chave mestra, emite desafios e confere respostas."""

    def __init__(self, mestra: bytes, nome: str = "hub", relogio: Callable[[], float] = time.monotonic):
        self._mestra = exigir_chave(mestra)
        self.nome = nome
        self._id = _identificador(nome)
        self._relogio = relogio
        self._registros: Dict[str, _Registro] = {}
        self._pendentes: Dict[bytes, _Pendente] = {}
        self._revogados: set = set()

    def cadastrar(self, dispositivo: str) -> bytes:
        """Autoriza um dispositivo e devolve a chave-base que será gravada nele."""
        _identificador(dispositivo)
        if dispositivo in self._revogados:
            raise ValueError("identificador revogado: a chave dele seria a mesma; use outro")
        self._registros.setdefault(dispositivo, _Registro())
        return chave_do_dispositivo(self._mestra, dispositivo)

    def _registro(self, dispositivo: str) -> _Registro:
        if dispositivo not in self._registros:
            raise ErroAutenticacao("dispositivo não autorizado")
        return self._registros[dispositivo]

    def revogar(self, dispositivo: str) -> None:
        """Retira a autorização e encerra a sessão. O identificador não volta a ser usado."""
        self._registro(dispositivo).sessao_atual = None
        del self._registros[dispositivo]
        self._revogados.add(dispositivo)
        self._descartar_desafios(dispositivo)

    def rotacionar(self, dispositivo: str) -> int:
        """Passa à época seguinte: sessão e desafios anteriores deixam de valer."""
        registro = self._registro(dispositivo)
        registro.epoca += 1
        registro.sessao_atual = None
        self._descartar_desafios(dispositivo)
        return registro.epoca

    def _descartar_desafios(self, dispositivo: Optional[str] = None) -> None:
        agora = self._relogio()
        self._pendentes = {n: p for n, p in self._pendentes.items()
                           if p.limite > agora and p.dispositivo != dispositivo}

    def desafiar(self, dispositivo: str) -> bytes:
        registro = self._registro(dispositivo)
        self._descartar_desafios()
        if len(self._pendentes) >= MAX_DESAFIOS:
            raise ErroAutenticacao("desafios pendentes demais")
        aleatorio = secrets.token_bytes(TAM_ALEATORIO)
        self._pendentes[aleatorio] = _Pendente(dispositivo, registro.epoca, self._relogio() + VALIDADE_DESAFIO_S)
        return _DESAFIO.pack(VERSAO, registro.epoca, aleatorio)

    def conferir(self, dispositivo: str, resposta: bytes) -> Tuple[bytes, Sessao]:
        """Confere a resposta e devolve (confirmação para o dispositivo, sessão)."""
        do_hub, do_dispositivo, prova = _abrir(_RESPOSTA, resposta)
        # O desafio sai da lista antes da conferência: vale uma tentativa, certa ou errada.
        pendente = self._pendentes.pop(do_hub, None)
        if pendente is None or pendente.limite <= self._relogio() or pendente.dispositivo != dispositivo:
            raise ErroAutenticacao("desafio desconhecido, vencido ou já usado")
        registro = self._registro(dispositivo)
        base = chave_do_dispositivo(self._mestra, dispositivo)
        chave = chave_da_epoca(base, "autenticacao", pendente.epoca)
        transcricao = _transcricao(self._id, dispositivo.encode(), pendente.epoca, do_hub, do_dispositivo)
        if not hmac.compare_digest(prova, _hmac(chave, b"dispositivo", transcricao)):
            raise ErroAutenticacao("prova inválida")
        marca = object()
        registro.sessao_atual = marca
        limite = self._relogio() + VALIDADE_SESSAO_S
        sessao = Sessao(base, pendente.epoca, transcricao, _HUB,
                        lambda: registro.sessao_atual is not marca or self._relogio() >= limite)
        return _hmac(chave, b"hub", transcricao), sessao


class Dispositivo:
    """Lado do dispositivo: guarda só a própria chave-base."""

    def __init__(self, nome: str, base: bytes, hub: str = "hub", relogio: Callable[[], float] = time.monotonic):
        self.nome = nome
        self._id = _identificador(nome)
        self._id_hub = _identificador(hub)
        self._base = exigir_chave(base)
        self._relogio = relogio
        self._epoca_minima = 1
        self._em_curso: Optional[Tuple[int, bytes, float]] = None
        self._sessao_atual: Optional[object] = None

    def encerrar(self) -> None:
        """Encerra a sessão e a autenticação em curso, por exemplo ao saber de uma revogação."""
        self._sessao_atual = None
        self._em_curso = None

    def responder(self, desafio: bytes) -> bytes:
        epoca, do_hub = _abrir(_DESAFIO, desafio)
        if epoca < self._epoca_minima:
            raise ErroAutenticacao("época anterior à última confirmada")
        do_dispositivo = secrets.token_bytes(TAM_ALEATORIO)
        transcricao = _transcricao(self._id_hub, self._id, epoca, do_hub, do_dispositivo)
        self._em_curso = (epoca, transcricao, self._relogio() + VALIDADE_DESAFIO_S)
        prova = _hmac(chave_da_epoca(self._base, "autenticacao", epoca), b"dispositivo", transcricao)
        return _RESPOSTA.pack(VERSAO, do_hub, do_dispositivo, prova)

    def concluir(self, confirmacao: bytes) -> Sessao:
        """Confere que quem respondeu é o hub verdadeiro e abre a sessão."""
        em_curso, self._em_curso = self._em_curso, None
        if em_curso is None or em_curso[2] <= self._relogio():
            raise ErroAutenticacao("nenhuma autenticação em curso")
        epoca, transcricao, _ = em_curso
        esperado = _hmac(chave_da_epoca(self._base, "autenticacao", epoca), b"hub", transcricao)
        if not hmac.compare_digest(confirmacao, esperado):
            raise ErroAutenticacao("confirmação inválida: hub não reconhecido")
        self._epoca_minima = epoca
        # Só com a confirmação conferida: uma tentativa falsa não derruba a sessão em uso.
        marca = object()
        self._sessao_atual = marca
        limite = self._relogio() + VALIDADE_SESSAO_S
        return Sessao(self._base, epoca, transcricao, _DISPOSITIVO,
                      lambda: self._sessao_atual is not marca or self._relogio() >= limite)


def _transcricao(hub: bytes, dispositivo: bytes, epoca: int, do_hub: bytes, do_dispositivo: bytes) -> bytes:
    return juntar(b"nautam/v1/hsl", hub, dispositivo, epoca.to_bytes(4, "big"), do_hub, do_dispositivo)


__all__ = ["Dispositivo", "ErroAutenticacao", "Hub", "Sessao"]
