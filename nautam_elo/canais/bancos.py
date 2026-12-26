"""Bancos públicos de áudio usados nos canais C3, C4 e C6. Eles NÃO entram no repositório.

    python3 -m nautam_elo.canais.bancos      baixa só os arquivos de bancos.json e confere cada um

`bancos.json` registra endereço, versão, licença, atribuição e o resumo SHA-256
(impressão digital) de cada arquivo usado. Os arquivos ficam na pasta indicada
pela variável NAUTAM_BANCOS (padrão: ~/.cache/nautam_elo). Só biblioteca padrão e NumPy.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import tarfile
import time
import urllib.error
import urllib.request
import wave
import zipfile
from functools import lru_cache
from pathlib import Path
from typing import Dict, Tuple

import numpy as np

PASTA = Path(os.environ.get("NAUTAM_BANCOS", Path.home() / ".cache" / "nautam_elo"))
MANIFESTO = Path(__file__).with_name("bancos.json")
CONJUNTOS = ("ajuste", "avaliacao")


def manifesto() -> dict:
    return json.loads(MANIFESTO.read_text(encoding="utf-8"))


def arquivos(banco: str, conjunto: str) -> Dict[str, str]:
    """Caminho dentro do banco -> SHA-256, para o conjunto de ajuste ou o de avaliação."""
    return {a["arquivo"]: a["sha256"] for a in manifesto()[banco][conjunto]}


def disponiveis() -> bool:
    return all((PASTA / a).is_file() for b in manifesto().values() for c in CONJUNTOS
               for a in arquivos(b["chave"], c))


@lru_cache(maxsize=None)
def ler(caminho: str, sha256: str) -> Tuple[np.ndarray, int]:
    """Primeiro canal de um WAV de 16 bits, entre -1 e 1, e a taxa. Recusa arquivo diferente do registrado."""
    bruto = (PASTA / caminho).read_bytes()
    if hashlib.sha256(bruto).hexdigest() != sha256:
        raise ValueError(f"{caminho} não é o arquivo registrado em bancos.json")
    with wave.open(io.BytesIO(bruto)) as w:
        if w.getsampwidth() != 2:
            raise ValueError(f"{caminho}: esperado áudio de 16 bits")
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").reshape(-1, w.getnchannels())
        return x[:, 0] / 32768.0, w.getframerate()


# --- Baixar só o que foi usado -------------------------------------------------------

def _pedir(url: str, faixa: str = "") -> bytes:
    cabecalhos = {"User-Agent": "nautam-elo", **({"Range": faixa} if faixa else {})}
    for tentativa in range(12):                      # o servidor recusa pedidos em sequência rápida
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=cabecalhos), timeout=60) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError):
            time.sleep(2 + tentativa)
    raise OSError(f"sem resposta de {url}")


class _ZipRemoto(io.RawIOBase):
    """Lê um .zip pela rede aos pedaços (pedido de faixa), sem baixar o arquivo inteiro."""
    BLOCO = 1 << 22

    def __init__(self, url: str, tamanho: int) -> None:
        self.url, self.tamanho, self.pos, self.blocos = url, tamanho, 0, {}

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, desloc: int, de_onde: int = 0) -> int:
        self.pos = desloc + (0, self.pos, self.tamanho)[de_onde]
        return self.pos

    def readinto(self, destino) -> int:
        fim = min(self.pos + len(destino), self.tamanho)
        dados = b""
        for b in range(self.pos // self.BLOCO, (max(fim, 1) - 1) // self.BLOCO + 1):
            if b not in self.blocos:
                a, z = b * self.BLOCO, min((b + 1) * self.BLOCO, self.tamanho) - 1
                self.blocos[b] = _pedir(self.url, f"bytes={a}-{z}")
            dados += self.blocos[b]
        dados = dados[self.pos % self.BLOCO:][:fim - self.pos]
        destino[:len(dados)] = dados
        self.pos += len(dados)
        return len(dados)


def _guardar(caminho: str, dados: bytes, sha256: str) -> None:
    if hashlib.sha256(dados).hexdigest() != sha256:
        raise ValueError(f"{caminho}: o arquivo baixado difere do registrado")
    (PASTA / caminho).parent.mkdir(parents=True, exist_ok=True)
    (PASTA / caminho).write_bytes(dados)
    print("ok", caminho)


def _baixar_do_zip(banco: dict, faltam: Dict[str, str]) -> None:
    with zipfile.ZipFile(io.BufferedReader(_ZipRemoto(banco["pacote"], banco["bytes"]))) as z:
        for a, h in faltam.items():
            _guardar(a, z.read(a), h)


def _baixar_do_tar(banco: dict, faltam: Dict[str, str]) -> None:
    """Um .tar.gz só se lê em sequência, do começo: para quando não falta mais nada."""
    pedido = urllib.request.Request(banco["pacote"], headers={"User-Agent": "nautam-elo"})
    with urllib.request.urlopen(pedido) as r, tarfile.open(fileobj=r, mode="r|gz") as t:
        procurados = (m for m in t if m.name in faltam)
        while faltam:
            membro = next(procurados, None)
            if membro is None:
                raise ValueError(f"fora do pacote: {sorted(faltam)}")
            _guardar(membro.name, t.extractfile(membro).read(), faltam.pop(membro.name))


def baixar() -> None:
    for banco in manifesto().values():
        registrados = {a: h for c in CONJUNTOS for a, h in arquivos(banco["chave"], c).items()}
        faltam = {a: h for a, h in registrados.items() if not (PASTA / a).is_file()}
        if faltam:
            (_baixar_do_zip if banco["pacote"].endswith(".zip") else _baixar_do_tar)(banco, faltam)


if __name__ == "__main__":
    baixar()
    print("bancos completos em", PASTA) if disponiveis() else print("faltam arquivos em", PASTA)
