"""HSL: autenticação desafio-resposta e mensagens íntegras entre hub e dispositivo.

    1. hub -> dispositivo   desafio   (época, número do hub)
    2. dispositivo -> hub   resposta  (número do dispositivo, prova)
    3. hub -> dispositivo   confirmação

As provas são HMAC-SHA-256 com chaves derivadas por HKDF. Depois da troca, cada
lado tem uma sessão com uma chave por sentido.

O que protege contra repetição não é o HMAC, e sim o estado: cada resposta aceita
vale uma vez, o desafio vence em segundos, e cada mensagem traz um contador que só
cresce. O hub não guarda desafios em aberto: ele os reconhece por uma etiqueta
própria. Pedidos em excesso não ocupam memória nem bloqueiam outros dispositivos,
e uma resposta forjada não estraga a verdadeira.

Rotação e revogação só sobrevivem a um reinício se o estado do hub for guardado:
ver o parâmetro `guardar`. Desafios e sessões não sobrevivem, de propósito.

Cada lado aceita só a sessão mais recente. No hub, a troca acontece na primeira
mensagem autêntica da sessão nova, para que ninguém derrube a atual apenas
retransmitindo uma autenticação. Rotação e revogação valem no hub no mesmo
instante, mas o dispositivo não é avisado: ele segue selando na sessão antiga, e o
hub recusa, até nova autenticação, vencimento ou encerrar().

Limites: não há cifra (o conteúdo é autêntico, não secreto) nem mecanismo
pós-quântico. Quem controla o meio sempre pode impedir a comunicação.
Experimental, sem análise independente.
"""

from __future__ import annotations

import hmac
import json
import secrets
import struct
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, Deque, Dict, List, NamedTuple, Optional, Set, Tuple

from .key_rotation import chave_da_epoca, chave_do_dispositivo, exigir_chave, hkdf, juntar

VERSAO = 1
TAM_ALEATORIO = 16
TAM_PROVA = 32
TAM_ETIQUETA = 16
VALIDADE_DESAFIO_S = 30.0
VALIDADE_SESSAO_S = 3600.0
MAX_EM_CURSO = 4
MAX_ID = 32

_NUMERO_HUB = struct.Struct(">Q8s16s")    # instante em ms, aleatório, etiqueta do hub
_DESAFIO = struct.Struct(">BI32s")
_RESPOSTA = struct.Struct(f">B32s{TAM_ALEATORIO}s{TAM_PROVA}s")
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


def _exigir_bytes(dado: bytes) -> bytes:
    if not isinstance(dado, bytes):
        raise ErroAutenticacao("entrada precisa ser bytes")
    return dado


def _abrir(formato: struct.Struct, dado: bytes) -> tuple:
    if len(_exigir_bytes(dado)) != formato.size or dado[0] != VERSAO:
        raise ErroAutenticacao("formato ou versão desconhecida")
    return formato.unpack(dado)[1:]


class Sessao:
    """Mensagens autenticadas, com uma chave por sentido e contador crescente."""

    def __init__(self, base: bytes, epoca: int, transcricao: bytes, lado: int, expira: Callable[[], bool],
                 ao_receber: Callable[[], None] = lambda: None):
        raiz = hkdf(chave_da_epoca(base, "sessao", epoca), sal=transcricao, contexto=b"nautam/v1/raiz")
        self.identificador = hkdf(raiz, contexto=b"nautam/v1/identificador", tamanho=8)
        self._chaves = [hkdf(raiz, contexto=juntar(b"nautam/v1/mensagem", bytes([s]))) for s in (_HUB, _DISPOSITIVO)]
        self._lado = lado
        self._expira = expira
        self._ao_receber = ao_receber
        self.perdidas = 0   # mensagens do outro lado que nunca chegaram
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
        _exigir_bytes(mensagem)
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
        self.perdidas += contador - self._recebida - 1
        self._recebida = contador
        self._ao_receber()
        return conteudo


@dataclass
class _Registro:
    epoca: int = 1
    emitidas: int = 0      # sessões abertas até agora
    em_uso: int = 0        # sessão mais recente que o dispositivo já usou


class Hub:
    """Guarda a chave mestra, emite desafios e confere respostas.

    `guardar` recebe o estado (bytes) antes de cada cadastro, rotação ou revogação
    valer; se falhar, a mudança não acontece. Ao reiniciar, passe o último estado em
    `estado`. Ele é autenticado, mas um estado antigo e verdadeiro é aceito: quem
    guarda precisa impedir a volta a uma cópia anterior.
    """

    def __init__(self, mestra: bytes, nome: str = "hub", relogio: Callable[[], float] = time.monotonic,
                 estado: Optional[bytes] = None, guardar: Callable[[bytes], None] = lambda _: None):
        self._mestra = exigir_chave(mestra)
        self.nome = nome
        self._id = _identificador(nome)
        self._relogio = relogio
        self._guardar = guardar
        self._chave_desafio = secrets.token_bytes(32)   # nova a cada início: desafio antigo não vale
        self._registros: Dict[str, _Registro] = {}
        self._revogados: Set[str] = set()
        self._usados: Dict[bytes, float] = {}
        if estado is not None:
            self._carregar(estado)

    # --- estado que precisa sobreviver a um reinício

    def _etiqueta_estado(self, corpo: bytes) -> bytes:
        return _hmac(hkdf(self._mestra, contexto=b"nautam/v1/estado"), self._id, corpo)

    def _mudar(self, epocas: Dict[str, int], revogados: Set[str]) -> None:
        corpo = json.dumps({"versao": VERSAO, "epocas": epocas, "revogados": sorted(revogados)}).encode()
        self._guardar(self._etiqueta_estado(corpo) + corpo)
        self._registros = {d: r if (r := self._registros.get(d)) and r.epoca == e else _Registro(e)
                           for d, e in epocas.items()}
        self._revogados = revogados

    def _epocas(self) -> Dict[str, int]:
        return {d: r.epoca for d, r in self._registros.items()}

    def _carregar(self, estado: bytes) -> None:
        etiqueta, corpo = _exigir_bytes(estado)[:TAM_PROVA], estado[TAM_PROVA:]
        if not hmac.compare_digest(etiqueta, self._etiqueta_estado(corpo)):
            raise ErroAutenticacao("estado alterado, de outro hub ou de outra chave mestra")
        lido = json.loads(corpo)
        if lido["versao"] != VERSAO:
            raise ErroAutenticacao("versão de estado desconhecida")
        self._registros = {d: _Registro(e) for d, e in lido["epocas"].items()}
        self._revogados = set(lido["revogados"])

    # --- dispositivos autorizados

    def cadastrar(self, dispositivo: str) -> bytes:
        """Autoriza um dispositivo e devolve a chave-base que será gravada nele."""
        _identificador(dispositivo)
        if dispositivo in self._revogados:
            raise ValueError("identificador revogado: a chave dele seria a mesma; use outro")
        if dispositivo not in self._registros:
            self._mudar({**self._epocas(), dispositivo: 1}, self._revogados)
        return chave_do_dispositivo(self._mestra, dispositivo)

    def _registro(self, dispositivo: str) -> _Registro:
        if dispositivo not in self._registros:
            raise ErroAutenticacao("dispositivo não autorizado")
        return self._registros[dispositivo]

    def revogar(self, dispositivo: str) -> None:
        """Retira a autorização e encerra a sessão. O identificador não volta a ser usado."""
        self._registro(dispositivo)
        epocas = self._epocas()
        del epocas[dispositivo]
        self._mudar(epocas, self._revogados | {dispositivo})

    def rotacionar(self, dispositivo: str) -> int:
        """Passa à época seguinte: sessão e desafios anteriores deixam de valer."""
        epoca = self._registro(dispositivo).epoca + 1
        self._mudar({**self._epocas(), dispositivo: epoca}, self._revogados)
        return epoca

    # --- autenticação

    def _etiqueta_desafio(self, dispositivo: str, epoca: int, inicio: bytes) -> bytes:
        return _hmac(self._chave_desafio, dispositivo.encode(), epoca.to_bytes(4, "big"), inicio)[:TAM_ETIQUETA]

    def desafiar(self, dispositivo: str) -> bytes:
        epoca = self._registro(dispositivo).epoca
        inicio = struct.pack(">Q8s", int(self._relogio() * 1000), secrets.token_bytes(8))
        return _DESAFIO.pack(VERSAO, epoca, inicio + self._etiqueta_desafio(dispositivo, epoca, inicio))

    def _exigir_desafio(self, dispositivo: str, epoca: int, numero: bytes) -> float:
        """Reconhece um desafio deste hub, ainda válido e não usado. Devolve quando vence."""
        inicio, etiqueta = numero[:-TAM_ETIQUETA], numero[-TAM_ETIQUETA:]
        emitido_ms, _, _ = _NUMERO_HUB.unpack(numero)
        vence = emitido_ms / 1000 + VALIDADE_DESAFIO_S
        if (not hmac.compare_digest(etiqueta, self._etiqueta_desafio(dispositivo, epoca, inicio))
                or self._relogio() >= vence or numero in self._usados):
            raise ErroAutenticacao("desafio desconhecido, vencido ou já usado")
        return vence

    def conferir(self, dispositivo: str, resposta: bytes) -> Tuple[bytes, Sessao]:
        """Confere a resposta e devolve (confirmação para o dispositivo, sessão)."""
        do_hub, do_dispositivo, prova = _abrir(_RESPOSTA, resposta)
        registro = self._registro(dispositivo)
        epoca = registro.epoca
        vence = self._exigir_desafio(dispositivo, epoca, do_hub)
        base = chave_do_dispositivo(self._mestra, dispositivo)
        chave = chave_da_epoca(base, "autenticacao", epoca)
        transcricao = _transcricao(self._id, dispositivo.encode(), epoca, do_hub, do_dispositivo)
        if not hmac.compare_digest(prova, _hmac(chave, b"dispositivo", transcricao)):
            raise ErroAutenticacao("prova inválida")
        # Só respostas verdadeiras ocupam a lista de usados, e só até o desafio vencer.
        agora = self._relogio()
        self._usados = {n: v for n, v in self._usados.items() if v > agora}
        self._usados[do_hub] = vence
        return _hmac(chave, b"hub", transcricao), self._abrir_sessao(dispositivo, registro, base, transcricao)

    def _abrir_sessao(self, dispositivo: str, registro: _Registro, base: bytes, transcricao: bytes) -> Sessao:
        registro.emitidas += 1
        numero, limite = registro.emitidas, self._relogio() + VALIDADE_SESSAO_S

        def expira() -> bool:
            return (self._registros.get(dispositivo) is not registro or numero < registro.em_uso
                    or self._relogio() >= limite)

        def em_uso() -> None:
            registro.em_uso = max(registro.em_uso, numero)

        return Sessao(base, registro.epoca, transcricao, _HUB, expira, em_uso)


class _EmCurso(NamedTuple):
    desafio: bytes
    resposta: bytes
    epoca: int
    transcricao: bytes
    limite: float


class Dispositivo:
    """Lado do dispositivo: guarda só a própria chave-base."""

    def __init__(self, nome: str, base: bytes, hub: str = "hub", relogio: Callable[[], float] = time.monotonic):
        self.nome = nome
        self._id = _identificador(nome)
        self._id_hub = _identificador(hub)
        self._base = exigir_chave(base)
        self._relogio = relogio
        self._epoca_minima = 1
        # Mais de uma, para que um desafio falso não apague a troca verdadeira. Quatro
        # desafios diferentes em seguida ainda a apagam: aí é preciso autenticar de novo.
        self._em_curso: Deque[_EmCurso] = deque(maxlen=MAX_EM_CURSO)
        self._sessao_atual: Optional[object] = None

    def encerrar(self) -> None:
        """Encerra a sessão e a autenticação em curso, por exemplo ao saber de uma revogação."""
        self._sessao_atual = None
        self._em_curso.clear()

    def responder(self, desafio: bytes) -> bytes:
        epoca, do_hub = _abrir(_DESAFIO, desafio)
        if epoca < self._epoca_minima:
            raise ErroAutenticacao("época anterior à última confirmada")
        for troca in self._validas():
            if troca.desafio == desafio:      # repetido: mesma resposta, sem ocupar outro lugar
                return troca.resposta
        do_dispositivo = secrets.token_bytes(TAM_ALEATORIO)
        transcricao = _transcricao(self._id_hub, self._id, epoca, do_hub, do_dispositivo)
        prova = _hmac(chave_da_epoca(self._base, "autenticacao", epoca), b"dispositivo", transcricao)
        resposta = _RESPOSTA.pack(VERSAO, do_hub, do_dispositivo, prova)
        self._em_curso.append(_EmCurso(desafio, resposta, epoca, transcricao, self._relogio() + VALIDADE_DESAFIO_S))
        return resposta

    def _validas(self) -> List[_EmCurso]:
        return [t for t in self._em_curso if t.limite > self._relogio()]

    def _confirmada(self, confirmacao: bytes) -> _EmCurso:
        validas = self._validas()
        if not validas:
            raise ErroAutenticacao("nenhuma autenticação em curso")
        for troca in validas:
            chave = chave_da_epoca(self._base, "autenticacao", troca.epoca)
            if hmac.compare_digest(confirmacao, _hmac(chave, b"hub", troca.transcricao)):
                return troca
        raise ErroAutenticacao("confirmação inválida: hub não reconhecido")

    def concluir(self, confirmacao: bytes) -> Sessao:
        """Confere que quem respondeu é o hub verdadeiro e abre a sessão."""
        # Só com a confirmação conferida algo muda: uma tentativa falsa não
        # derruba a sessão em uso nem a troca em andamento.
        troca = self._confirmada(_exigir_bytes(confirmacao))
        self._em_curso.clear()
        self._epoca_minima = troca.epoca
        marca = object()
        self._sessao_atual = marca
        limite = self._relogio() + VALIDADE_SESSAO_S
        return Sessao(self._base, troca.epoca, troca.transcricao, _DISPOSITIVO,
                      lambda: self._sessao_atual is not marca or self._relogio() >= limite)


def _transcricao(hub: bytes, dispositivo: bytes, epoca: int, do_hub: bytes, do_dispositivo: bytes) -> bytes:
    return juntar(b"nautam/v1/hsl", hub, dispositivo, epoca.to_bytes(4, "big"), do_hub, do_dispositivo)


__all__ = ["Dispositivo", "ErroAutenticacao", "Hub", "Sessao"]
