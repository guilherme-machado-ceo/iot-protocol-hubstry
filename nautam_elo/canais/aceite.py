"""Aceite indevido: com que frequência o receptor aceita uma mensagem que não foi enviada.

    python3 -m nautam_elo.canais.aceite resultado-aceite.json [lotes de 500 mil sequências por ensaio]

Só a etapa de decisão é exercitada, sem áudio, com as mesmas funções do receptor
(`corrigir`, `conferir` e `decidir` de v2/receber_suave.py). Cinco ensaios:

A  sequências aleatórias: 15 símbolos, segunda opção e ordem de confiança sorteados;
B  quadros corrompidos, confiança sem informação: a palavra de uma leitura real
   com 2 a 4 símbolos trocados (logo além do que o código corrige, o caso em que
   o minuto mais vezes continua plausível); a ordem de confiança é sorteada;
C  quadros corrompidos, confiança informativa: como B, mas os símbolos trocados
   ficam entre os menos confiáveis e a segunda opção é a certa em metade deles;
D  como B, com exatamente 3 símbolos trocados;
E  como B, com exatamente 2 símbolos trocados.

São cenários ensaiados, e não uma prova do pior caso possível: não passam por
áudio, e um canal real pode errar de outro jeito.

Em cada um conta-se o que o receptor atual aceita errado (a primeira leitura, que
o receptor suave repete) e o que as tentativas extras aceitam errado a mais.
O relógio de quem recebe marca 30 minutos depois da leitura.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from nautam_elo import formato as v1
from nautam_elo.experimentos import Z95, alvos
from nautam_elo.v2 import formato as fm
from nautam_elo.v2 import receber_suave as rs

LOTE = 500_000
SEMENTE = 20261226
ERROS_FIXOS = {"D": 3, "E": 2}


def limite_superior(k: int, n: int) -> float:
    """Limite superior de 95% (Wilson) para uma proporção com k casos em n."""
    p, z2 = k / n, Z95 ** 2
    return float((p + z2 / (2 * n) + Z95 * np.sqrt(p * (1 - p) / n + z2 / (4 * n * n))) / (1 + z2 / n))


def _lote(ensaio: str, sorteio: np.random.Generator, palavras: np.ndarray, minutos: np.ndarray) -> tuple:
    n = LOTE
    qual = sorteio.integers(len(palavras), size=n)
    certa, agora = palavras[qual], minutos[qual] + 30
    confianca = sorteio.random((n, 15))
    if ensaio == "A":
        primeira = sorteio.integers(16, size=(n, 15))
    else:
        erros = np.full(n, ERROS_FIXOS[ensaio]) if ensaio in ERROS_FIXOS else sorteio.integers(2, 5, size=n)
        trocado = np.argsort(sorteio.random((n, 15)), axis=1) < erros[:, None]
        primeira = np.where(trocado, certa ^ sorteio.integers(1, 16, size=(n, 15)), certa)
    segunda = primeira ^ sorteio.integers(1, 16, size=(n, 15))
    if ensaio == "C":
        confianca = confianca + ~trocado                  # os trocados são os menos confiáveis
        segunda = np.where(trocado & (sorteio.random((n, 15)) < 0.5), certa, segunda)
    return primeira, segunda, np.argsort(confianca, axis=1), certa, agora


def medir(lotes: int = 20) -> dict:
    sensores = v1.carregar_plano()
    validos = rs.enderecos_validos(sensores)
    msgs = [fm.Mensagem(sensores[a.indice].razao, a.leitura["minuto_unix"],
                        int(a.leitura[sensores[a.indice].grandeza.nome] - sensores[a.indice].grandeza.minimo))
            for a in alvos()]
    palavras = np.array([fm.codificar(m) for m in msgs])
    minutos = np.array([m.minuto_unix for m in msgs])
    saida: dict = {"sequencias_por_ensaio": lotes * LOTE, "semente": SEMENTE,
                   "tentativas_extras_por_quadro": rs.TENTATIVAS,
                   "janela_do_minuto": list(rs.JANELA_MIN), "ensaios": {}}
    for ensaio in "ABCDE":
        n = atual = extra = recuperadas = 0
        for lote in range(lotes):
            sorteio = np.random.default_rng([SEMENTE, ord(ensaio), lote])
            primeira, segunda, ordem, certa, agora = _lote(ensaio, sorteio, palavras, minutos)
            lidas, resolvidas = rs.corrigir(primeira)                       # o receptor atual
            aceitas = resolvidas & rs.conferir(lidas, validos, None)
            errada = aceitas & (lidas != certa).any(axis=1)
            resto = ~aceitas                                                # só o que ele recusou vai às extras
            for a in np.unique(agora):                                      # uma hora de relógio por vez
                sel = resto & (agora == a)
                novas, tentativa = rs.decidir(rs.Opcoes(primeira[sel], segunda[sel], ordem[sel]), validos, int(a))
                igual = (novas == certa[sel]).all(axis=1)
                extra += int(np.sum((tentativa > 0) & ~igual))
                recuperadas += int(np.sum((tentativa > 0) & igual))
            n, atual = n + len(primeira), atual + int(errada.sum())
        saida["ensaios"][ensaio] = {
            "sequencias": n, "erradas_aceitas_pelo_receptor_atual": atual,
            "erradas_aceitas_a_mais_pelas_tentativas_extras": extra, "certas_recuperadas_pelas_extras": recuperadas,
            "taxa_do_atual": atual / n, "taxa_do_suave": (atual + extra) / n,
            "limite_superior_95_do_suave": limite_superior(atual + extra, n)}
    return saida


if __name__ == "__main__":
    args = sys.argv[1:]
    texto = json.dumps(medir(int(args[1]) if len(args) > 1 else 20), ensure_ascii=False, indent=1)
    Path(args[0]).write_text(texto + "\n", encoding="utf-8") if args else print(texto)
