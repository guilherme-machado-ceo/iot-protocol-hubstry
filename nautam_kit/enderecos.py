"""Plano de endereços da loja virtual sobre a árvore de razões do H16.

H16 é o conjunto das 159 razões a/b com 1 <= a, b <= 16 em termos mínimos. O hub
fica na fundamental 1/1. Cada papel é um galho da árvore: a razão-raiz do papel e
tudo o que descende dela, uma faixa contínua. Cada dispositivo é uma razão dentro
do galho do seu papel.

O caminho da raiz do papel até o dispositivo diz a que estação ele pertence: o
mesmo caminho, a partir da raiz do papel "estacao", leva à estação. Assim, o
endereço sozinho responde "que papel?" e "de qual estação?".
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from nautam_elo.arvore import NOS, caminho, descende

HUB = Fraction(1)
PAPEL_ESTACAO = "estacao"
ARQUIVO = Path(__file__).with_name("plano.json")
_POR_CAMINHO = {no[0]: razao for razao, no in NOS.items()}
_FORMATO = re.compile(r"[1-9][0-9]*/[1-9][0-9]*")


class ErroPlano(ValueError):
    """Endereço ou plano recusado."""


def texto(razao: Fraction) -> str:
    """Forma escrita do endereço: sempre "a/b", inclusive "1/1"."""
    return f"{razao.numerator}/{razao.denominator}"


def razao(endereco: str) -> Fraction:
    """Lê "a/b" e recusa o que não é uma razão do H16 em termos mínimos."""
    if not isinstance(endereco, str) or not _FORMATO.fullmatch(endereco):
        raise ErroPlano(f"endereço {endereco!r} não tem a forma a/b")
    a, b = map(int, endereco.split("/"))
    valor = Fraction(a, b)
    if valor not in NOS:
        raise ErroPlano(f"razão {endereco} fora do H16")
    if texto(valor) != endereco:
        raise ErroPlano(f"razão {endereco} não está em termos mínimos: use {texto(valor)}")
    return valor


def _papel_de(valor: Fraction, papeis: Dict[str, Fraction]) -> Optional[str]:
    """Papel em cujo galho a razão está."""
    return next((papel for papel, raiz in papeis.items() if descende(valor, raiz)), None)


@dataclass(frozen=True)
class Item:
    endereco: str
    papel: str
    estacao: str


@dataclass(frozen=True)
class Plano:
    papeis: Dict[str, Fraction]      # papel -> razão-raiz do galho
    dispositivos: Tuple[Item, ...]

    def identificar(self, endereco: str) -> Tuple[str, Optional[str]]:
        """Papel e estação de um endereço, só pela posição dele na árvore."""
        valor = razao(endereco)
        if valor == HUB:
            return "hub", None
        papel = _papel_de(valor, self.papeis)
        if papel is None:
            raise ErroPlano(f"endereço {endereco} fora dos intervalos dos papéis")
        estacao = self._estacao(valor, papel)
        if estacao is None:
            raise ErroPlano(f"endereço {endereco} não tem estação correspondente no H16")
        return papel, texto(estacao)

    def _estacao(self, valor: Fraction, papel: str) -> Optional[Fraction]:
        sufixo = caminho(valor)[len(caminho(self.papeis[papel])):]
        return _POR_CAMINHO.get(caminho(self.papeis[PAPEL_ESTACAO]) + sufixo)

    def enderecos(self, papel: str) -> List[str]:
        """Endereços utilizáveis do papel: os do galho dele cuja estação também existe no H16.

        Vêm dos mais próximos da raiz do papel aos mais distantes.
        """
        raiz = self.papeis[papel]
        galho = [r for r in NOS if descende(r, raiz) and self._estacao(r, papel) is not None]
        return [texto(r) for r in sorted(galho, key=lambda r: (len(caminho(r)), caminho(r)))]

    def capacidade(self) -> Dict[str, int]:
        """Capacidade matemática: endereços distintos por papel, contados um a um."""
        return {papel: len(self.enderecos(papel)) for papel in self.papeis}

    def estacoes_completas(self) -> List[str]:
        """Estações que têm endereço disponível em todos os papéis."""
        por_papel = [{self.identificar(e)[1] for e in self.enderecos(p)} for p in self.papeis]
        return [e for e in self.enderecos(PAPEL_ESTACAO) if all(e in estacoes for estacoes in por_papel)]


def _exigir_galho_livre(papel: str, papeis: Dict[str, Fraction]) -> None:
    outros = {p: r for p, r in papeis.items() if p != papel}
    if papeis[papel] == HUB or _papel_de(papeis[papel], outros):
        raise ErroPlano(f"o intervalo do papel {papel} se sobrepõe a outro ou ao hub")


def _ler_papeis(raizes: Dict[str, str]) -> Dict[str, Fraction]:
    papeis = {papel: razao(raiz) for papel, raiz in raizes.items()}
    if PAPEL_ESTACAO not in papeis:
        raise ErroPlano(f"o plano precisa do papel {PAPEL_ESTACAO!r}")
    for papel in papeis:
        _exigir_galho_livre(papel, papeis)
    return papeis


def _ler_item(plano: Plano, endereco: str, papel: str) -> Item:
    if papel not in plano.papeis:
        raise ErroPlano(f"papel desconhecido: {papel}")
    achado, estacao = plano.identificar(endereco)
    if achado != papel:
        raise ErroPlano(f"endereço {endereco} fora do intervalo do papel {papel}")
    return Item(endereco, papel, estacao)


def _exigir_enderecos_unicos(itens: List[Item]) -> None:
    vistos = set()
    for item in itens:
        if item.endereco in vistos:
            raise ErroPlano(f"endereço repetido: {item.endereco}")
        vistos.add(item.endereco)


def _exigir_estacoes(itens: List[Item]) -> None:
    estacoes = {i.endereco for i in itens if i.papel == PAPEL_ESTACAO}
    for item in itens:
        if item.estacao not in estacoes:
            raise ErroPlano(f"o dispositivo {item.endereco} pertence à estação {item.estacao}, que não está no plano")


def montar(dados: dict) -> Plano:
    """Confere o plano pela matemática da árvore e devolve-o pronto para uso."""
    if dados.get("hub") != texto(HUB):
        raise ErroPlano("o hub fica na fundamental 1/1")
    plano = Plano(_ler_papeis(dados["papeis"]), ())
    itens = [_ler_item(plano, d["endereco"], d["papel"]) for d in dados["dispositivos"]]
    _exigir_enderecos_unicos(itens)
    _exigir_estacoes(itens)
    return Plano(plano.papeis, tuple(itens))


def carregar_plano(arquivo: Path = ARQUIVO) -> Plano:
    return montar(json.loads(Path(arquivo).read_text(encoding="utf-8")))


def identificar(endereco: str) -> Tuple[str, Optional[str]]:
    """Recebe só o endereço e devolve (papel, estação), com os papéis do plano padrão."""
    return carregar_plano().identificar(endereco)


def plano_para(n: int, base: Optional[Plano] = None) -> Plano:
    """Plano com n dispositivos, uma estação completa por vez. Nunca repete endereço."""
    base = base or carregar_plano()
    total = sum(base.capacidade().values())
    if n > total:
        raise ErroPlano(f"{n} dispositivos não cabem: o plano comporta {total} endereços distintos")
    ordem = {estacao: i for i, estacao in enumerate(base.enderecos(PAPEL_ESTACAO))}
    itens = [_ler_item(base, endereco, papel) for papel in base.papeis for endereco in base.enderecos(papel)]
    itens.sort(key=lambda item: ordem[item.estacao])      # ordenação estável: em cada estação, a ordem dos papéis
    return Plano(base.papeis, tuple(itens[:n]))


__all__ = ["ErroPlano", "HUB", "Item", "Plano", "carregar_plano", "identificar", "montar", "plano_para", "razao", "texto"]
