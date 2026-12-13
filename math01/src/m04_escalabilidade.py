"""M04 — Escalabilidade: endereçamento, capacidade simultânea e throughput.

Três grandezas distintas (não confundir):
    A. Capacidade de endereçamento — identidades estáveis que o protocolo
       pode atribuir: |O_16| = 318 por fundamental f0 (razão x polaridade),
       mais a dimensão de slot quando a população excede o espaço estático.
    B. Capacidade simultânea — canais recuperáveis num único quadro de 10 ms:
       |C| = 61 no HPM-D48 (M03); 12 no design de escala atual (16-bit,
       escala fixa para 12 tons).
    C. Throughput lógico — valores por segundo = canais_ativos / duração do
       quadro; por dispositivo = throughput / população.

Modelo de multiplexação determinística (TDMA sobre o plano FDM):
    dispositivo d (0-indexado) -> canal c = d mod C, slot t = floor(d / C),
    com T = ceil(M / C) slots por superquadro. A injetividade é garantida
    quando M <= C * T, o que se cumpre por construção.
"""

from __future__ import annotations

import json
import math
from fractions import Fraction
from math import comb
from pathlib import Path

from . import constants as c
from .m01_fundamentos import conjunto_hn
from .m03_expansao import classificacao_completa

N_RESULTADOS = Path(__file__).resolve().parents[1] / "results"

# Populações experimentais da missão.
POPUACOES = (12, 100, 1000, 10000, 100000)


# ---------------------------------------------------------------------------
# A. Endereçamento
# ---------------------------------------------------------------------------

def capacidade_enderecagem(m: int) -> dict:
    """Identidades por fundamental e bandas necessárias."""
    por_f0 = 318  # |O_16|
    return {
        "identidades_por_f0": por_f0,
        "bandas_necessarias_12_canais": math.ceil(m / 12),
        "bandas_necessarias_318": math.ceil(m / por_f0),
        "modelo_identidade": "(f0, a/b, polaridade); se m > 318, entra o slot: (f0, a/b, polaridade, slot)",
    }


def colisao_hash_enderecos(tamanho: int = 159, bits: int = 48) -> float:
    """Probabilidade de aniversário: C(tamanho, 2) / 2^bits."""
    return comb(tamanho, 2) / (2.0**bits)


# ---------------------------------------------------------------------------
# B/C. Multiplexação determinística e throughput
# ---------------------------------------------------------------------------

def modelo_multiplexacao(m: int, c_canais: int, duracao_quadro_s: float, iq: bool = False) -> dict:
    """Superquadro T slots x C canais (+ quadratura opcional).

    Cada dispositivo ocupa um par (canal, slot) distinto por superquadro e
    transmite uma vez por superquadro: refresh = 1 / (T * duracao)."""
    capacidade_bin = c_canais * (2 if iq else 1)
    t = math.ceil(m / capacidade_bin)
    capacidade = t * capacidade_bin
    refresh_dispositivo_hz = 1.0 / (t * duracao_quadro_s)
    throughput_total = capacidade_bin / duracao_quadro_s
    return {
        "populacao": m,
        "canais_por_slot": c_canais,
        "quadratura_iq": iq,
        "slots_t": t,
        "superquadro_ms": 1000.0 * t * duracao_quadro_s,
        "capacidade": capacidade,
        "lugar_ocioso": capacidade - m,
        "refresh_por_dispositivo_hz": refresh_dispositivo_hz,
        "throughput_total_valores_por_s": throughput_total,
        "quota_por_dispositivo_valores_por_s": throughput_total / m,
    }


# ---------------------------------------------------------------------------
# D. Colisões
# ---------------------------------------------------------------------------

def analise_colissoes() -> dict:
    """Colisões estruturais no HPM-D48 (detalhe em M03)."""
    d48 = classificacao_completa()
    bins = [u["bin"] for u in d48["utilizaveis"]]
    vizinhos_1_bin = 0
    for i in range(len(bins)):
        for j in range(i + 1, len(bins)):
            if abs(bins[i] - bins[j]) == 1:
                vizinhos_1_bin += 1
    hpm12 = [int(u["bin"]) for u in d48["utilizaveis"]
             if u["razao"] in {f"{a}/{b}" for _, a, b, _ in c.HPM10_DEFS}]
    min_sep_hpm12 = min(abs(x - y) for i, x in enumerate(hpm12) for y in hpm12[i + 1:])
    return {
        "conjunto_utilizavel_61": {
            "pares_com_separacao_1_bin": vizinhos_1_bin,
            "nota": "o receptor Goertzel (bins conhecidos) e imune; o decodificador cego exige maximo local estrito e pode perder o tom de menor amplitude em pares colados",
        },
        "tabela_hpm12": {"menor_separacao_bins": min_sep_hpm12},
        "alias": {
            "canais_colidentes": d48["qtd_alias"],
            "colapsados_em_dc": d48["qtd_alias_dc"],
            "nyquist_degenerados": d48["qtd_nyquist_degenerados"],
            "incoerentes_vazamento": d48["qtd_incoerentes"],
        },
        "hash_enderecos": {
            "p_colisao_159_enderecos_48bits": colisao_hash_enderecos(159),
            "p_colisao_318_enderecos_48bits": colisao_hash_enderecos(318),
        },
    }


# ---------------------------------------------------------------------------
# E. Sincronização
# ---------------------------------------------------------------------------

def analise_sincronizacao() -> dict:
    """Custo de sincronização e tolerância a desvio de frequência (CFO)."""
    # Tolerância de CFO para detecção: amplitude minima (0.1) atenuada por
    # sinc(delta_k) deve permanecer acima do limiar de presenca (0.05).
    # Resolve sinc(x) = 0.5 em x.
    alvos = [x / 10000.0 for x in range(1, 10000)]
    delta_estrela = None
    for x in alvos:
        if abs(math.sin(math.pi * x) / (math.pi * x) - 0.5) < 1e-9:
            delta_estrela = x
            break
    if delta_estrela is None:  # refino por bisseção
        lo, hi = 0.0, 1.0
        for _ in range(200):
            mid = (lo + hi) / 2
            if math.sin(math.pi * mid) / (math.pi * mid) > 0.5:
                lo = mid
            else:
                hi = mid
        delta_estrela = (lo + hi) / 2
    return {
        "periodo_de_ressincronizacao_d48_s": 0.01,
        "custo_por_quadro_independente_de_populacao": True,
        "tolerancia_cfo_bin": delta_estrela,
        "tolerancia_cfo_hz": delta_estrela * c.D48_DF,
        "critario": f"sinc(delta_k) >= {c.LIMIAR_PRESENCA / c.AMPLITUDE_MIN} (amplitude minima {c.AMPLITUDE_MIN} acima do limiar {c.LIMIAR_PRESENCA})",
        "nota": "com bins inteiros o custo de sincronizacao cresce com o numero de quadros (T), nao com a populacao M",
    }


# ---------------------------------------------------------------------------
# Relatório consolidado M04
# ---------------------------------------------------------------------------

def relatorio() -> dict:
    d48 = classificacao_completa()
    c_util = d48["qtd_utilizaveis"]  # 61
    linhas = []
    for m in POPUACOES:
        base = modelo_multiplexacao(m, c_util, c.D48_DURACAO)
        iq = modelo_multiplexacao(m, c_util, c.D48_DURACAO, iq=True)
        linhas.append(
            {
                "fdm_apenas": base,
                "fdm_com_quadratura": iq,
                "enderecamento": capacidade_enderecagem(m),
            }
        )
    return {
        "modulo": "M04",
        "definicoes": {
            "capacidade_enderecamento": "identidades estaveis (f0, a/b, polaridade [, slot])",
            "capacidade_simultanea": "canais recuperaveis em um unico quadro de 10 ms",
            "throughput_logico": "valores por segundo no plano digital (simulacao, nao radio)",
        },
        "constantes": {
            "canais_utilizaveis_d48": c_util,
            "canais_do_design_atual": 12,
            "duracao_quadro_s": c.D48_DURACAO,
            "identidades_por_f0": 318,
        },
        "populacoes": linhas,
        "colissoes": analise_colissoes(),
        "sincronizacao": analise_sincronizacao(),
    }


def main() -> dict:
    rep = relatorio()
    N_RESULTADOS.mkdir(parents=True, exist_ok=True)
    destino = N_RESULTADOS / "m04_escalabilidade.json"
    destino.write_text(json.dumps(rep, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    resumo = ", ".join(
        f"{l['fdm_apenas']['populacao']}: T={l['fdm_apenas']['slots_t']}, "
        f"{l['fdm_apenas']['superquadro_ms']:.0f} ms, "
        f"{l['fdm_apenas']['refresh_por_dispositivo_hz']:.3f} Hz/dispositivo"
        for l in rep["populacoes"]
    )
    print(f"M04: {resumo}; evidencia em {destino}")
    return rep


if __name__ == "__main__":
    main()
