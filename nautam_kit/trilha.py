"""Trilha de auditoria: um registro por evento, cada um preso ao anterior.

Cada registro leva o resumo SHA-256 (função que transforma um dado numa
impressão digital) do registro anterior. Mudar, tirar ou trocar de lugar um
registro do começo ou do meio quebra essa corrente.

A corrente sozinha tem dois pontos cegos. Ela não percebe a retirada dos últimos
registros, e não percebe uma trilha refeita por inteiro, porque qualquer pessoa
pode recalcular os resumos. Por isso, ao encerrar, gera-se um compromisso
separado: o resumo final e a quantidade de eventos, autenticados por HMAC
(código de autenticação de mensagem com chave) com uma chave própria.

O que continua sem proteção: quem tem a chave do compromisso pode refazer trilha
e compromisso; quem troca os dois juntos por um par antigo e verdadeiro não é
percebido; e um evento que nunca foi registrado não deixa rastro.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from typing import List, NamedTuple, Optional

from security.key_rotation import exigir_chave, juntar

GENESE = "0" * 64
VERSAO = 1
_CONTEXTO = b"nautam/kit/v1/compromisso"
_TIPOS = {"versao": int, "dados": str, "eventos": int, "resumo_final": str, "autenticacao": str}


def _canonico(dado: dict) -> bytes:
    return json.dumps(dado, sort_keys=True, separators=(",", ":")).encode()


def resumo(registro: dict) -> str:
    """SHA-256 de todos os campos do registro, menos o próprio resumo."""
    return hashlib.sha256(_canonico({k: v for k, v in registro.items() if k != "resumo"})).hexdigest()


class Trilha:
    def __init__(self) -> None:
        self.registros: List[dict] = []

    def registrar(self, **campos: object) -> dict:
        anterior = self.registros[-1]["resumo"] if self.registros else GENESE
        registro = {"seq": len(self.registros) + 1, **campos, "dados": "virtuais", "anterior": anterior}
        registro["resumo"] = resumo(registro)
        self.registros.append(registro)
        return registro

    def compromisso(self, chave: bytes) -> dict:
        return compromisso(self.registros, chave)


def _etiqueta(chave: bytes, campos: dict) -> str:
    """HMAC de todos os campos do compromisso, menos a própria etiqueta."""
    return hmac.digest(exigir_chave(chave), juntar(_CONTEXTO, _canonico(campos)), "sha256").hex()


def compromisso(registros: List[dict], chave: bytes) -> dict:
    """Resumo final e quantidade de eventos, autenticados com a chave do compromisso."""
    final = registros[-1]["resumo"] if registros else GENESE
    campos = {"versao": VERSAO, "dados": "virtuais", "eventos": len(registros), "resumo_final": final}
    return {**campos, "autenticacao": _etiqueta(chave, campos)}


class Laudo(NamedTuple):
    integra: bool            # nenhum problema encontrado
    completa: bool           # houve compromisso autêntico para conferir o fim e a quantidade
    problemas: List[str]

    def texto(self) -> str:
        if self.problemas:
            return "TRILHA ADULTERADA:\n" + "\n".join(f"  - {p}" for p in self.problemas)
        if self.completa:
            return "Trilha íntegra. Verificação completa: corrente, quantidade e resumo final conferem com o compromisso."
        return ("Nenhuma inconsistência na corrente. VERIFICAÇÃO PARCIAL: sem compromisso autêntico, não dá para "
                "perceber registros retirados do fim, acrescentados no fim ou uma trilha refeita por inteiro.")


def _tem_campos(registro: object) -> bool:
    return (isinstance(registro, dict) and {"seq", "anterior", "resumo"} <= registro.keys()
            and isinstance(registro["seq"], int))


def _conferir_registro(r: dict, primeiro: bool, esperado: int, anterior: Optional[str]) -> List[str]:
    achados = []
    if r["seq"] != esperado:
        causa = ("começo removido" if primeiro and r["seq"] > 1
                 else "registro removido, acrescentado ou fora de ordem")
        achados.append(f"traz o número {r['seq']}, e o esperado era {esperado} ({causa})")
    if resumo(r) != r["resumo"]:
        achados.append("conteúdo não confere com o resumo (registro alterado)")
    if anterior is not None and r["anterior"] != anterior:
        achados.append("não se liga ao registro anterior (corrente quebrada)")
    return achados


def _corrente(registros: List[dict]) -> List[str]:
    problemas, anterior, esperado = [], GENESE, 1
    for posicao, r in enumerate(registros, 1):
        if _tem_campos(r):
            achados = _conferir_registro(r, posicao == 1, esperado, anterior)
            # Compara com o vizinho: uma retirada gera um aviso só, e não um por registro.
            anterior, esperado = r["resumo"], r["seq"] + 1
        else:
            achados = ["registro sem os campos da corrente"]
            anterior, esperado = None, posicao + 1
        problemas += [f"posição {posicao}: {achado}" for achado in achados]
    return problemas


def _compromisso_autentico(compromisso_: dict, chave: bytes) -> bool:
    """Campos exatos, com tipos exatos (1.0 e True não valem 1), versão conhecida e etiqueta correta."""
    if not isinstance(compromisso_, dict) or {c: type(v) for c, v in compromisso_.items()} != _TIPOS:
        return False
    campos = {c: v for c, v in compromisso_.items() if c != "autenticacao"}
    etiqueta = compromisso_["autenticacao"].encode("utf-8", "replace")
    return campos["versao"] == VERSAO and hmac.compare_digest(etiqueta, _etiqueta(chave, campos).encode())


def _conferir_fim(registros: List[dict], eventos: int, final: str) -> List[str]:
    achados = []
    if len(registros) != eventos:
        causa = "removidos" if len(registros) < eventos else "acrescentados"
        achados.append(f"a trilha tem {len(registros)} registros e o compromisso espera {eventos} (registros {causa})")
    ultimo = registros[-1].get("resumo") if registros and isinstance(registros[-1], dict) else GENESE
    if ultimo != final:
        achados.append("o último registro não é o que o compromisso fixou")
    return achados


def verificar(registros: List[dict], compromisso_: Optional[dict] = None, chave: Optional[bytes] = None) -> Laudo:
    """Confere a corrente e, havendo compromisso e chave, a quantidade e o resumo final."""
    problemas = _corrente(registros)
    if compromisso_ is None or chave is None:
        return Laudo(not problemas, False, problemas)
    if not _compromisso_autentico(compromisso_, chave):
        return Laudo(False, False, problemas + ["compromisso não confere com a chave: foi alterado ou a chave é outra"])
    problemas += _conferir_fim(registros, compromisso_["eventos"], compromisso_["resumo_final"])
    return Laudo(not problemas, True, problemas)


def salvar(registros: List[dict], arquivo: Path) -> None:
    """Um registro por linha, em JSON."""
    Path(arquivo).write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in registros),
                             encoding="utf-8")


def _sem_campo_repetido(pares: List[tuple]) -> dict:
    campos = dict(pares)
    if len(campos) != len(pares):     # o JSON ficaria com o último valor e esconderia o outro da verificação
        raise ValueError("arquivo com campo repetido")
    return campos


def ler_json(texto: str) -> object:
    return json.loads(texto, object_pairs_hook=_sem_campo_repetido)


def ler(arquivo: Path) -> List[dict]:
    linhas = Path(arquivo).read_text(encoding="utf-8").split("\n")
    return [ler_json(linha) for linha in linhas if linha.strip()]


__all__ = ["GENESE", "Laudo", "Trilha", "compromisso", "ler", "ler_json", "resumo", "salvar", "verificar"]
