"""Derivação e rotação de chaves do Nautam.

Usa HKDF (RFC 5869), método padronizado para derivar chaves de uma chave
mestra. Cada chave tem um contexto próprio: a de um dispositivo não serve a
outro, a de autenticação não serve a mensagens e a de uma época não serve à
seguinte.

A rotação troca a época. Quem conhece a chave de uma época não obtém a de
outra. Quem conhece a chave-base do dispositivo obtém todas: não há sigilo
futuro (forward secrecy), e uma chave-base exposta exige revogar o dispositivo.
"""

from __future__ import annotations

import hashlib
import hmac

TAMANHO_CHAVE = 32
_BLOCO = hashlib.sha256().digest_size


def hkdf(chave: bytes, *, sal: bytes = b"", contexto: bytes = b"", tamanho: int = TAMANHO_CHAVE) -> bytes:
    """HKDF-SHA-256 (RFC 5869): extrai e expande."""
    if not 0 < tamanho <= 255 * _BLOCO:
        raise ValueError("tamanho de chave fora do limite do HKDF")
    prk = hmac.digest(sal or bytes(_BLOCO), chave, "sha256")
    saida, bloco = b"", b""
    for i in range(1, -(-tamanho // _BLOCO) + 1):
        bloco = hmac.digest(prk, bloco + contexto + bytes([i]), "sha256")
        saida += bloco
    return saida[:tamanho]


def juntar(*campos: bytes) -> bytes:
    """Une campos com o tamanho de cada um, para que ("ab","c") difira de ("a","bc")."""
    return b"".join(len(c).to_bytes(2, "big") + c for c in campos)


def exigir_chave(chave: bytes) -> bytes:
    if not isinstance(chave, bytes) or len(chave) < TAMANHO_CHAVE:
        raise ValueError(f"a chave precisa ter pelo menos {TAMANHO_CHAVE} bytes aleatórios")
    return chave


def chave_do_dispositivo(mestra: bytes, dispositivo: str) -> bytes:
    """Chave-base gravada em um dispositivo. A mestra nunca sai do hub."""
    return hkdf(exigir_chave(mestra), contexto=juntar(b"nautam/v1/dispositivo", dispositivo.encode()))


def chave_da_epoca(base: bytes, uso: str, epoca: int) -> bytes:
    """Chave de um uso ("autenticacao", "sessao") numa época."""
    return hkdf(exigir_chave(base), contexto=juntar(b"nautam/v1/epoca", uso.encode(), epoca.to_bytes(4, "big")))


__all__ = ["TAMANHO_CHAVE", "chave_da_epoca", "chave_do_dispositivo", "exigir_chave", "hkdf", "juntar"]
