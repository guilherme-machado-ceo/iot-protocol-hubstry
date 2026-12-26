"""Loja virtual: um hub e dispositivos que se autenticam e trocam mensagens pelo meio.

Duas partes ficam separadas de propósito:

* determinística: endereços, leituras, ordem e instantes. Vêm do plano, do
  arquivo de cenário e de um relógio virtual, e se repetem a cada execução;
* aleatória: chaves, desafios, sessões, etiquetas e o pseudônimo do perfil. Vêm
  só do módulo `secrets` e mudam a cada execução.

Toda mensagem passa por `selar` e `abrir` de `security`. A autenticação usa o
endereço como identificador: a chave de um dispositivo fica presa ao endereço dele.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

from security import Dispositivo, ErroAutenticacao, Hub, Sessao
from security import hsl_auth

from .enderecos import HUB, Plano, carregar_plano, texto
from .meio import CONFIRMACAO, DESAFIO, MENSAGEM, PRONTO, RESPOSTA, Meio, MeioMemoria, Quadro
from .senml import para_senml
from .trilha import Trilha

CENARIO = Path(__file__).with_name("cenario.json")
AVISO = ("VALORES VIRTUAIS de exemplo: nenhum aparelho, nenhuma pessoa, nenhum dado real. "
         "Maturidade: TRL 3 (nível de maturidade tecnológica 3 de 9, prova de conceito).")
_ISO = "%Y-%m-%dT%H:%M:%SZ"
_HUB = texto(HUB)


class RelogioVirtual:
    """Relógio que só anda quando o cenário manda. Nunca volta."""

    def __init__(self, inicio: float = 0.0) -> None:
        self.agora = float(inicio)

    def __call__(self) -> float:
        return self.agora

    def ir_para(self, instante: float) -> None:
        if instante < self.agora:
            raise ValueError("o relógio virtual não anda para trás")
        self.agora = float(instante)


def ler_instante(escrito: str) -> int:
    return int(datetime.strptime(escrito, _ISO).replace(tzinfo=timezone.utc).timestamp())


def escrever_instante(segundos: float) -> str:
    return datetime.fromtimestamp(segundos, timezone.utc).strftime(_ISO)


def cabecalho(mensagem: bytes) -> Tuple[str, int, str]:
    """Sessão, contador e etiqueta de uma mensagem selada, lidos do formato de `security`."""
    _, sessao, _, contador = hsl_auth._CABECALHO.unpack(mensagem[:hsl_auth._CABECALHO.size])
    return sessao.hex(), contador, mensagem[-hsl_auth.TAM_ETIQUETA:].hex()


def _da_mensagem(mensagem: bytes, conteudo: bytes = b"") -> dict:
    """O que a trilha guarda de uma mensagem: nunca o conteúdo, só o resumo dele."""
    if len(mensagem) < hsl_auth._CABECALHO.size + hsl_auth.TAM_ETIQUETA:
        return {}
    sessao, contador, etiqueta = cabecalho(mensagem)
    return {"sessao": sessao, "contador": contador, "etiqueta": etiqueta,
            "resumo_conteudo": hashlib.sha256(conteudo).hexdigest() if conteudo else None}


class Loja:
    def __init__(self, plano: Optional[Plano] = None, meio: Optional[Meio] = None,
                 relogio: Optional[RelogioVirtual] = None) -> None:
        self.plano = plano or carregar_plano()
        self.meio = meio or MeioMemoria()
        self.relogio = relogio or RelogioVirtual()
        self.trilha = Trilha()
        self.pseudonimo = "perfil-" + secrets.token_hex(6)     # sem relação com pessoa alguma
        self.mestra = secrets.token_bytes(32)                  # nunca aparece em saída
        self.hub = Hub(self.mestra, _HUB, self.relogio)
        self.dispositivos: Dict[str, Dispositivo] = {
            i.endereco: Dispositivo(i.endereco, self.hub.cadastrar(i.endereco), _HUB, self.relogio)
            for i in self.plano.dispositivos}
        self.desafios: List[str] = []
        self._no_hub: Dict[str, Sessao] = {}
        self._no_dispositivo: Dict[str, Sessao] = {}

    # --- trilha -------------------------------------------------------------------

    def _registrar(self, endereco: str, **campos: object) -> None:
        try:
            papel, estacao = self.plano.identificar(endereco)
        except ValueError:
            papel, estacao = "desconhecido", None
        self.trilha.registrar(
            instante=escrever_instante(self.relogio()), endereco=endereco, papel=papel, estacao=estacao,
            **{"sessao": None, "contador": 0, "etiqueta": None, "resumo_conteudo": None, **campos})

    def _retirar(self, destino: str, tipo: str) -> Quadro:
        try:
            quadro = self.meio.receber(destino)
        except LookupError:
            raise ErroAutenticacao(f"nada chegou quando se esperava {tipo}") from None
        if quadro.tipo != tipo:
            raise ErroAutenticacao(f"chegou {quadro.tipo} quando se esperava {tipo}")
        return quadro

    # --- autenticação -------------------------------------------------------------

    def autenticar(self, endereco: str, dispositivo: Optional[Dispositivo] = None) -> None:
        """Desafio, resposta e confirmação pelo meio, e um "pronto" do dispositivo já na sessão nova.

        O hub só troca de sessão ao abrir o "pronto". Assim, uma autenticação que não
        termina, por falha ou interferência, deixa a sessão em uso como estava.
        `dispositivo` permite pôr outro no lugar do cadastrado.
        """
        try:
            d = dispositivo or self.dispositivos.get(endereco)
            if d is None:
                raise ErroAutenticacao("dispositivo fora do plano")
            desafio = self.hub.desafiar(endereco)
            self.desafios.append(desafio.hex())
            self.meio.enviar(Quadro(_HUB, endereco, DESAFIO, desafio))
            self.meio.enviar(Quadro(endereco, _HUB, RESPOSTA, d.responder(self._retirar(endereco, DESAFIO).dados)))
            confirmacao, nova = self.hub.conferir(endereco, self._retirar(_HUB, RESPOSTA).dados)
            self.meio.enviar(Quadro(_HUB, endereco, CONFIRMACAO, confirmacao))
            self._no_dispositivo[endereco] = d.concluir(self._retirar(endereco, CONFIRMACAO).dados)
            self.meio.enviar(Quadro(endereco, _HUB, PRONTO, self._no_dispositivo[endereco].selar(PRONTO.encode())))
            nova.abrir(self._retirar(_HUB, PRONTO).dados)
            self._no_hub[endereco] = nova
        except ErroAutenticacao as erro:
            self._registrar(endereco, evento="autenticacao", sentido="hub<->dispositivo", resultado=f"recusado: {erro}")
            raise
        self._registrar(endereco, evento="autenticacao", sentido="hub<->dispositivo", resultado="aceito",
                        sessao=self._no_hub[endereco].identificador.hex())

    def revogar(self, endereco: str) -> None:
        self.hub.revogar(endereco)
        self._registrar(endereco, evento="revogacao", sentido="hub", resultado="aceito")

    # --- mensagens ----------------------------------------------------------------

    def receber(self, destino: str) -> dict:
        """O destinatário retira a próxima mensagem do meio e a abre. Recusa vai para a trilha."""
        quadro = self._retirar(destino, MENSAGEM)
        endereco, sentido, sessoes = ((quadro.origem, "dispositivo->hub", self._no_hub) if destino == _HUB
                                      else (destino, "hub->dispositivo", self._no_dispositivo))
        try:
            if endereco not in sessoes:
                raise ErroAutenticacao("sem sessão: autentique antes")
            conteudo = sessoes[endereco].abrir(quadro.dados)
        except ErroAutenticacao as erro:
            self._registrar(endereco, evento="mensagem", sentido=sentido, resultado=f"recusado: {erro}", **_da_mensagem(quadro.dados))
            raise
        aberto = json.loads(conteudo)
        self._registrar(endereco, evento=aberto["evento"], sentido=sentido, resultado="aceito", **_da_mensagem(quadro.dados, conteudo))
        return aberto

    def _enviar(self, endereco: str, evento: str, corpo: dict, do_hub: bool) -> dict:
        sessoes = self._no_hub if do_hub else self._no_dispositivo
        if endereco not in sessoes:
            raise ErroAutenticacao("sem sessão: autentique antes")
        conteudo = json.dumps({"evento": evento, "instante": escrever_instante(self.relogio()),
                               "perfil": self.pseudonimo, "virtual": True, **corpo},
                              sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
        origem, destino = (_HUB, endereco) if do_hub else (endereco, _HUB)
        try:
            selada = sessoes[endereco].selar(conteudo)
        except ErroAutenticacao as erro:                       # sessão vencida ou encerrada: nada sai
            self._registrar(endereco, evento="mensagem", resultado=f"recusado: {erro}",
                            sentido="hub->dispositivo" if do_hub else "dispositivo->hub")
            raise
        self.meio.enviar(Quadro(origem, destino, MENSAGEM, selada))
        return self.receber(destino)

    def do_dispositivo(self, endereco: str, evento: str, corpo: dict) -> dict:
        """O dispositivo sela, o meio leva, o hub abre. Devolve o que o hub leu."""
        return self._enviar(endereco, evento, corpo, do_hub=False)

    def do_hub(self, endereco: str, evento: str, corpo: dict) -> dict:
        """O hub sela, o meio leva, o dispositivo abre. Devolve o que o dispositivo leu."""
        return self._enviar(endereco, evento, corpo, do_hub=True)


_DETERMINISTICOS = ("seq", "instante", "endereco", "papel", "estacao", "evento", "sentido", "contador", "resultado")


class Resultado(NamedTuple):
    loja: Loja
    inicio: int
    eventos: List[dict]
    senml: List[dict]
    compromisso: dict
    chave_compromisso: bytes

    def deterministico(self) -> dict:
        """O que precisa ser idêntico em toda execução."""
        return {"inicio": self.inicio, "eventos": self.eventos, "senml": self.senml,
                "trilha": [{c: r[c] for c in _DETERMINISTICOS} for r in self.loja.trilha.registros]}

    def aleatorio(self) -> dict:
        """O que precisa ser diferente em toda execução. Nenhuma chave entra aqui."""
        registros = self.loja.trilha.registros
        return {"pseudonimo": self.loja.pseudonimo, "desafios": self.loja.desafios,
                "sessoes": sorted({r["sessao"] for r in registros if r["sessao"]}),
                "etiquetas": [r["etiqueta"] for r in registros if r["etiqueta"]],
                "resumo_final": self.compromisso["resumo_final"], "autenticacao": self.compromisso["autenticacao"]}


def _rodar_evento(loja: Loja, inicio: int, e: dict) -> dict:
    loja.relogio.ir_para(inicio + e["t"])
    if "de" in e:
        endereco, enviar, sentido, origem = e["de"], loja.do_dispositivo, "dispositivo->hub", "dispositivo virtual"
    else:
        endereco, enviar, sentido, origem = e["para"], loja.do_hub, "hub->dispositivo", "hub virtual"
    corpo = {campo: e[campo] for campo in ("medidas", "origem") if campo in e}
    lido = enviar(endereco, e["evento"], corpo)
    papel, estacao = loja.plano.identificar(endereco)
    return {"t": e["t"], "instante": lido["instante"], "endereco": endereco, "papel": papel, "estacao": estacao,
            "evento": lido["evento"], "sentido": sentido, "origem": lido.get("origem", origem),
            "medidas": lido["medidas"]}


def rodar_cenario(arquivo: Path = CENARIO, plano: Optional[Plano] = None, meio: Optional[Meio] = None) -> Resultado:
    """Autentica todos os dispositivos do plano e percorre os eventos do arquivo, na ordem e nos instantes dele."""
    cenario = json.loads(Path(arquivo).read_text(encoding="utf-8"))
    inicio = ler_instante(cenario["inicio"])
    loja = Loja(plano, meio, RelogioVirtual(inicio))
    for item in loja.plano.dispositivos:
        loja.autenticar(item.endereco)
    eventos = [_rodar_evento(loja, inicio, e) for e in cenario["eventos"]]
    chave = secrets.token_bytes(32)
    return Resultado(loja, inicio, eventos, para_senml(eventos, inicio), loja.trilha.compromisso(chave), chave)


__all__ = ["AVISO", "CENARIO", "Loja", "RelogioVirtual", "Resultado", "cabecalho", "rodar_cenario"]
