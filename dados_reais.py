"""Leituras públicas reais usadas pelo dashboard. Só biblioteca padrão, sem chave.

Fontes (as mesmas do Nautam Live):
  - ONS (Operador Nacional do Sistema Elétrico): balanço de energia horário, CC BY 4.0.
  - SMTR (Secretaria Municipal de Transportes do Rio): GPS dos ônibus, CC BY 4.0.

Regra: se a fonte falhar, levanta FonteIndisponivel. Nunca há valor substituto.
Coordenadas dos ônibus não são lidas para exibição nem devolvidas.
"""

from __future__ import annotations

import gzip
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

UA = "nautam-dashboard/1.0 (Hubstry)"
TIMEOUT_S = 15

ONS_BUCKET = "ons-aws-prod-opendata"
ONS_PREFIXO = "dataset/balanco_energia_subsistema_ho"
ONS_BYTES_FINAIS = 8192
ONS_IDADE_MAXIMA = timedelta(hours=72)
ONS_CAMPOS = ["id_subsistema", "nom_subsistema", "din_instante", "val_gerhidraulica", "val_gertermica",
              "val_gereolica", "val_gersolar", "val_carga", "val_intercambio"]
# (coluna, nome, máximo da faixa em MWmed): mesmas faixas de server/src/live/protocolo.ts.
ONS_SERIES = [("val_carga", "Carga", 110000.0), ("val_gerhidraulica", "Geração hidráulica", 80000.0),
              ("val_gereolica", "Geração eólica", 30000.0), ("val_gersolar", "Geração solar", 30000.0)]

SMTR_BASE = "https://its.mobilidade.rio/v1/geolocalizacao/veiculos"
SMTR_SERVICO = "483"
SMTR_IDADE_MAXIMA = timedelta(seconds=240)
SMTR_FUTURO = timedelta(seconds=10)
SMTR_VELOCIDADE_MAXIMA = 100.0
CANAIS = 12

ATRIBUICAO = {
    "ons": "Operador Nacional do Sistema Elétrico (ONS), Dados Abertos — CC BY 4.0",
    "smtr": "Secretaria Municipal de Transportes — SMTR, Prefeitura da Cidade do Rio de Janeiro — PCRJ — CC BY 4.0",
}


class FonteIndisponivel(RuntimeError):
    """A fonte pública não respondeu com dado válido e atual."""


@dataclass(frozen=True)
class Leitura:
    nome: str
    valor: float
    unidade: str
    maximo: float
    observado_em: datetime


def _abrir(url, cabecalhos=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip", **(cabecalhos or {})})
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
        corpo = r.read()
        return gzip.decompress(corpo) if r.headers.get("Content-Encoding") == "gzip" else corpo


def _do_sin(campos: list[str]) -> bool:
    return len(campos) == len(ONS_CAMPOS) and campos[0].strip() == "SIN"


def _linha_do_sin(texto: str) -> dict:
    """Última linha completa do SIN (Sistema Interligado Nacional) na cauda do CSV."""
    linhas = [linha.rstrip("\r").split(";") for linha in texto.split("\n")]
    sin = list(filter(_do_sin, linhas))
    if not sin:
        raise FonteIndisponivel("ONS: nenhuma linha do SIN no arquivo")
    return dict(zip(ONS_CAMPOS, sin[-1]))


def _numero(v) -> float | None:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None


def _instante_ons(c: dict, agora: datetime) -> datetime:
    # din_instante vem no horário de Brasília (UTC-3, sem horário de verão desde 2019).
    quando = datetime.strptime(c["din_instante"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone(timedelta(hours=-3)))
    if quando > agora:
        raise FonteIndisponivel(f"ONS: leitura com data futura ({quando:%d/%m/%Y %H:%M}, horário de Brasília)")
    if agora - quando > ONS_IDADE_MAXIMA:
        raise FonteIndisponivel(f"ONS: última leitura é antiga ({quando:%d/%m/%Y %H:%M}, horário de Brasília)")
    return quando.astimezone(timezone.utc)


def interpretar_ons(texto: str, agora: datetime) -> list[Leitura]:
    c = _linha_do_sin(texto)
    quando = _instante_ons(c, agora)
    valores = [(nome, _numero(c[coluna]), maximo) for coluna, nome, maximo in ONS_SERIES]
    out = [Leitura(nome, v, "MWmed", maximo, quando) for nome, v, maximo in valores if v is not None]
    if not out:
        raise FonteIndisponivel("ONS: linha sem valores numéricos")
    return out


def _cauda_ons(ano: int) -> str:
    arquivo = f"BALANCO_ENERGIA_SUBSISTEMA_{ano}.csv"
    faixa = {"Range": f"bytes=-{ONS_BYTES_FINAIS}", "Accept-Encoding": "identity"}
    try:
        return _abrir(f"https://{ONS_BUCKET}.s3.amazonaws.com/{ONS_PREFIXO}/{arquivo}", faixa).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        # O S3 responde 301 sem Location; a região certa vem no cabeçalho.
        regiao = e.headers.get("x-amz-bucket-region")
        if e.code in (301, 307) and regiao:
            url = f"https://{ONS_BUCKET}.s3.{regiao}.amazonaws.com/{ONS_PREFIXO}/{arquivo}"
            return _abrir(url, faixa).decode("utf-8", "replace")
        raise


def _arquivo_ausente(e: Exception) -> bool:
    return isinstance(e, urllib.error.HTTPError) and e.code in (403, 404)


def ler_ons(agora: datetime | None = None) -> list[Leitura]:
    agora = agora or datetime.now(timezone.utc)
    erro = None
    for ano in (agora.year, agora.year - 1):  # na virada do ano o arquivo novo pode não existir
        try:
            return interpretar_ons(_cauda_ons(ano), agora)
        except (OSError, ValueError) as e:
            erro = e
            if not _arquivo_ausente(e):
                break
    raise FonteIndisponivel(f"ONS: {erro}") from erro


def _validar_envelope(envelope) -> list:
    if not isinstance(envelope, dict) or not isinstance(envelope.get("data"), list):
        raise FonteIndisponivel("SMTR: resposta fora do formato esperado")
    if envelope.get("next_cursor"):
        raise FonteIndisponivel("SMTR: resposta incompleta")
    return envelope["data"]


def _velocidade(v) -> float:
    n = _numero(v)
    if n is None or n < 0:
        raise ValueError("velocidade inválida")
    return n


def _atual(p: tuple, agora: datetime) -> bool:
    return -SMTR_FUTURO <= agora - p[1] <= SMTR_IDADE_MAXIMA


def _posicao(r) -> tuple | None:
    """(ônibus, instante, velocidade, fornecedor), ou None se o registro é inválido."""
    try:
        quando = datetime.fromisoformat(r["datetime"].replace("Z", "+00:00"))
        posicao = (str(r["id_veiculo"]), quando, _velocidade(r["velocidade"]), str(r.get("fornecedor") or ""))
        return posicao if r["servico"] == SMTR_SERVICO else None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def interpretar_smtr(envelope: dict, agora: datetime) -> list[Leitura]:
    """Velocidade atual de até 12 ônibus da linha, um registro por veículo, em ordem de identificação."""
    validas = filter(None, map(_posicao, _validar_envelope(envelope)))
    posicoes = [p for p in validas if _atual(p, agora)]
    if not posicoes:
        raise FonteIndisponivel("SMTR: nenhum ônibus com telemetria atual na linha")
    # Mais recente vence; em empate, fornecedor em ordem alfabética e menor velocidade.
    # Ordena do pior para o melhor: o último de cada ônibus é o que fica no dicionário.
    posicoes.sort(key=lambda p: (-p[1].timestamp(), p[3], p[2]), reverse=True)
    melhor = {vid: (v, quando) for vid, quando, v, _ in posicoes}
    return [Leitura(f"Ônibus {vid}", melhor[vid][0], "km/h", SMTR_VELOCIDADE_MAXIMA, melhor[vid][1])
            for vid in sorted(melhor)[:CANAIS]]


def ler_smtr(agora: datetime | None = None) -> list[Leitura]:
    agora = agora or datetime.now(timezone.utc)
    minuto = agora.replace(second=0, microsecond=0) - timedelta(minutes=2)  # último minuto fechado e publicado
    q = urllib.parse.urlencode({"sistema": "sppo", "servico": SMTR_SERVICO,
                                "minuto_utc": minuto.strftime("%Y-%m-%dT%H:%M:%SZ"), "limit": 5000})
    try:
        envelope = json.loads(_abrir(f"{SMTR_BASE}?{q}"))
    except (OSError, ValueError) as e:
        raise FonteIndisponivel(f"SMTR: {e}") from e
    return interpretar_smtr(envelope, agora)


def amplitude(l: Leitura) -> float:
    """Normalização do perfil HPM-D48: a = 0,1 + 0,9 × valor/máximo, limitada à faixa."""
    return 0.1 + 0.9 * min(1.0, max(0.0, l.valor / l.maximo))


def saturada(l: Leitura) -> bool:
    """Acima da faixa: o excesso não é transmitido e não pode ser recuperado."""
    return l.valor > l.maximo


def valor_de(a: float, l: Leitura) -> float:
    return min(1.0, max(0.0, (a - 0.1) / 0.9)) * l.maximo
