"""Leitor do METAR (boletim meteorológico de aeroporto) publicado pela NOAA,
a agência de oceanos e atmosfera dos Estados Unidos. Sem chave e sem custo.

Só devolve observação real e recente. Falta de dado nunca vira valor.
"""

from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timezone
from typing import Dict, List, Sequence, Tuple

from nautam_elo.formato import TEMPERATURA, VENTO

URL = "https://aviationweather.gov/api/data/metar"
AGENTE = "nautam-elo/1 (+https://hubstry.dev)"
IDADE_MAXIMA = 2 * 3600
FUTURO_MAXIMO = 10 * 60


class FonteIndisponivel(RuntimeError):
    pass


def baixar(estacoes: Sequence[str], espera: float = 20) -> List[dict]:
    pedido = urllib.request.Request(f"{URL}?ids={','.join(estacoes)}&format=json",
                                    headers={"User-Agent": AGENTE})
    try:
        with urllib.request.urlopen(pedido, timeout=espera) as resp:
            registros = json.load(resp)
    except (OSError, ValueError) as erro:
        raise FonteIndisponivel(f"METAR indisponível: {erro}") from erro
    if not isinstance(registros, list):
        raise FonteIndisponivel("METAR em formato inesperado")
    return registros


def _do_boletim(texto: str) -> Tuple[int, int]:
    """Temperatura e vento extraídos do boletim original, para conferência."""
    corpo = texto.split(" RMK")[0]
    vento = re.search(r"\s(?:\d{3}|VRB)(\d{2,3})(?:G\d{2,3})?KT\b", corpo)
    temp = re.search(r"\s(M?)(\d{2})/(?:M?\d{2})?(?=\s|$|=)", corpo)
    if not vento or not temp:
        raise ValueError("boletim sem vento em nós ou sem temperatura")
    return int(temp[2]) * (-1 if temp[1] else 1), int(vento[1])


def _conferir_origem(texto: str, estacao: str, observado: float) -> None:
    """Estação e hora do boletim original têm de ser as dos metadados.

    O boletim traz só dia, hora e minuto (UTC). Comparar com a data completa de
    obsTime resolve virada de mês e de ano sem adivinhar nada.
    """
    cab = re.match(r"(?:(?:METAR|SPECI)\s+)?(?:COR\s+)?([A-Z][A-Z0-9]{3})\s+(\d{6})Z\s", texto)
    if not cab:
        raise ValueError("boletim sem estação ou sem horário")
    if cab[1] != estacao:
        raise ValueError(f"boletim é da estação {cab[1]}, não de {estacao}")
    if cab[2] != datetime.fromtimestamp(observado, timezone.utc).strftime("%d%H%M"):
        raise ValueError("horário do boletim difere do horário do registro")


def _conferir_idade(idade: float) -> None:
    if idade < -FUTURO_MAXIMO:
        raise ValueError("data no futuro")
    if idade > IDADE_MAXIMA:
        raise ValueError(f"observação de {idade / 3600:.1f} h atrás")


def _campos(reg: dict) -> Tuple[float, float, int, str]:
    try:
        campos = float(reg["obsTime"]), float(reg["temp"]), int(reg["wspd"]), reg["rawOb"]
    except (KeyError, TypeError) as erro:
        raise ValueError(f"registro incompleto: {erro}") from erro
    if not isinstance(campos[3], str):
        raise ValueError("registro incompleto: boletim ausente")
    return campos


def _conferir_faixa(temp: int, vento: int) -> None:
    for grandeza, valor in ((TEMPERATURA, temp), (VENTO, vento)):
        if not grandeza.minimo <= valor <= grandeza.maximo:
            raise ValueError(f"{grandeza.nome} {valor} fora da faixa do plano")


def _ler(reg: dict, agora: float) -> dict:
    """Uma leitura válida, ou ValueError com o motivo da recusa."""
    observado, temp_campo, vento_campo, boletim = _campos(reg)
    _conferir_origem(boletim, reg["icaoId"], observado)
    _conferir_idade(agora - observado)
    temp, vento = _do_boletim(boletim)
    if abs(temp_campo - temp) > 0.51 or vento_campo != vento:
        raise ValueError("campos não batem com o boletim original")
    _conferir_faixa(temp, vento)
    return {"minuto_unix": int(observado) // 60, "temperatura": temp, "vento": vento}


def _mais_recentes(registros: Sequence[dict]) -> Dict[str, dict]:
    validos = [r for r in registros if isinstance(r, dict)]
    return {r.get("icaoId"): r for r in sorted(validos, key=lambda r: r.get("obsTime") or 0)}


def validar(registros: Sequence[dict], estacoes: Sequence[str],
            agora: float) -> Tuple[Dict[str, dict], Dict[str, str]]:
    """Separa o que serve do que não serve, com o motivo de cada recusa.

    Só o registro mais recente de cada estação conta: se ele for ruim, a
    leitura anterior não é usada no lugar.
    """
    boas: Dict[str, dict] = {}
    recusas: Dict[str, str] = {}
    por_estacao = _mais_recentes(registros)
    for est in estacoes:
        if est not in por_estacao:
            recusas[est] = "sem observação na fonte"
            continue
        try:
            boas[est] = _ler(por_estacao[est], agora)
        except ValueError as erro:
            recusas[est] = str(erro)
    return boas, recusas
