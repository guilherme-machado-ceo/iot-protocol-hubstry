"""M01 — Fundamentação matemática do Nautam IoT Protocol.

Verificação formal, com aritmética exata (frações e inteiros):
    1. Cardinalidade H16 = 159 (definição retangular, decisão D2).
    2. Cardinalidade Omnigrid O_16 = 318.
    3. Propriedades das razões racionais reduzidas.
    4. Prioridade dos canais P(a/b) = 1/(a+b).
    5. Períodos de ressincronização T_sync = lcm(b_i)/f0.

Teoremas (demonstrações em RELATORIO_MATEMATICO.md, seção 2):
    T1  |H_N| = 2 * sum(phi(k), k=1..N) - 1
    T2  |O_N| = 2 * |H_N|
    T3  espaçamento mínimo de H_N = 1/(N*(N-1))  (N >= 2)
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import gcd, lcm
from pathlib import Path

N_RESULTADOS = Path(__file__).resolve().parents[1] / "results"


# ---------------------------------------------------------------------------
# Aritmética básica exata
# ---------------------------------------------------------------------------

def euler_totient(n: int) -> int:
    """Fator de Euler phi(n): contagem de inteiros em [1, n] coprimos com n."""
    if n <= 0:
        raise ValueError("n deve ser positivo")
    resultado = n
    p = 2
    resto = n
    while p * p <= resto:
        if resto % p == 0:
            while resto % p == 0:
                resto //= p
            resultado -= resultado // p
        p += 1
    if resto > 1:
        resultado -= resultado // resto
    return resultado


def conjunto_hn(n: int) -> set[Fraction]:
    """H_N = {a/b : 1 <= a, b <= N, mdc(a, b) = 1}, definição retangular."""
    if n < 1:
        raise ValueError("N deve ser >= 1")
    return {
        Fraction(a, b)
        for b in range(1, n + 1)
        for a in range(1, n + 1)
        if gcd(a, b) == 1
    }


def cardinalidade_por_formula(n: int) -> int:
    """T1: |H_N| = 2 * sum(phi(k) for k in 1..N) - 1."""
    return 2 * sum(euler_totient(k) for k in range(1, n + 1)) - 1


def omnigrid_2d(n: int = 16) -> list[dict]:
    """O_N = H_N x {-1, +1}, com endereço O(a/b, +) / O(a/b, -)."""
    hn = sorted(conjunto_hn(n), key=lambda f: f)
    grade = []
    for indice, razao in enumerate(hn):
        a, b = razao.numerator, razao.denominator
        for polaridade in (1, -1):
            grade.append(
                {
                    "id": indice * 2 + (0 if polaridade == 1 else 1),
                    "a": a,
                    "b": b,
                    "razao": razao,
                    "polaridade": polaridade,
                    "endereco": f"O({a}/{b}, {'+' if polaridade == 1 else '-'})",
                }
            )
    return grade


# ---------------------------------------------------------------------------
# Propriedades das razões racionais reduzidas
# ---------------------------------------------------------------------------

def espacamento_minimo_hn(n: int) -> tuple[Fraction, list[tuple[Fraction, Fraction]]]:
    """T3: menor |r - r'| entre razões distintas de H_N, e os pares que o atingem."""
    razoes = sorted(conjunto_hn(n), key=lambda f: f)
    # Em conjunto ordenado de frações, o mínimo entre pares de vizinhos
    # domina o mínimo global: para r < s < t, t - r > s - r e t - r > t - s.
    minimo: Fraction | None = None
    pares: list[tuple[Fraction, Fraction]] = []
    for r, s in zip(razoes, razoes[1:]):
        gap = s - r
        if minimo is None or gap < minimo:
            minimo = gap
            pares = [(r, s)]
        elif gap == minimo:
            pares.append((r, s))
    assert minimo is not None
    return minimo, pares


def verificacao_injetividade_enderecos(n: int = 16) -> dict:
    """P1/P2: unicidade do par reduzido e simetria r <-> 1/r."""
    grade = omnigrid_2d(n)
    enderecos = [g["endereco"] for g in grade]
    unicidade = len(set(enderecos)) == len(enderecos)
    h = conjunto_hn(n)
    simetria = all(Fraction(1, r) in h for r in h)
    fixo = [r for r in h if r == 1 / r]
    return {"enderecos_unicos": unicidade, "simetria_mirrored": simetria, "pontos_fixos": [str(r) for r in fixo]}


def contagem_por_denominador(n: int) -> dict:
    """P3: #{a/b em H_N : denominador exato = b} = #{a em [1, N] : mdc(a, b) = 1}.

    Atenção: sob a definição retangular (decisão D2), isso NÃO é phi(b) —
    phi(b) conta numeradores a em [1, b]. A soma sobre todos os
    denominadores é |H_N| (partição por denominador exato), e para b = N o
    valor é phi(N), pois a percorre exatamente [1, b]."""
    contagem = {}
    for b in range(1, n + 1):
        contagem[b] = sum(1 for a in range(1, n + 1) if gcd(a, b) == 1)
    return {
        "por_denominador": {str(k): v for k, v in contagem.items()},
        "soma": sum(contagem.values()),
        "particao_conferida_com_cardinalidade": sum(contagem.values()) == cardinalidade_por_formula(n),
        "caso_b_igual_n_igual_phi": contagem[n] == euler_totient(n),
    }


def adjacencias_farey(n: int) -> dict:
    """P5: para vizinhos r = a/b < c/d = s no H_N ordenado,

        s - r = (bc - ad) / (bd),  com (bc - ad) inteiro positivo,

    e o caso (bc - ad) = 1 coincide com a adjacência na sequência de Farey
    de ordem N. Pelo emespelhamento r <-> 1/r, o conjunto retangular
    ordenado é uma cadeia de Farey completa: TODOS os vizinhos têm
    (bc - ad) = 1 (verificado por computação: os 158 pares de H16)."""
    razoes = sorted(conjunto_hn(n), key=lambda f: f)
    incoerentes = []
    k_igual_1 = 0
    valores_k: dict[int, int] = {}
    for r, s in zip(razoes, razoes[1:]):
        a, b = r.numerator, r.denominator
        c, d = s.numerator, s.denominator
        k = b * c - a * d
        valores_k[k] = valores_k.get(k, 0) + 1
        if k < 1 or s - r != Fraction(k, b * d):
            incoerentes.append((str(r), str(s)))
        if k == 1:
            k_igual_1 += 1
    return {
        "total_vizinhos": len(razoes) - 1,
        "vizinhos_farey_k_1": k_igual_1,
        "distribuicao_k": {str(k): v for k, v in sorted(valores_k.items())},
        "incoerentes": incoerentes,
    }


# ---------------------------------------------------------------------------
# Prioridade dos canais
# ---------------------------------------------------------------------------

def prioridade(a: int, b: int) -> Fraction:
    """P(a/b) = 1/(a+b)."""
    return Fraction(1, a + b)


def analise_prioridade(n: int = 16, hpm_defs: tuple | None = None) -> dict:
    """P4: faixa, ordem e empates da prioridade em H_N e na tabela HPM."""
    h = conjunto_hn(n)
    pares = [(r.numerator, r.denominator, r) for r in h]
    por_prioridade: dict[Fraction, list[str]] = {}
    for a, b, r in pares:
        por_prioridade.setdefault(prioridade(a, b), []).append(f"{a}/{b}")
    maximo = max(prioridade(a, b) for a, b, _ in pares)
    minimo = min(prioridade(a, b) for a, b, _ in pares)
    atingem_max = sorted(por_prioridade[maximo])
    atingem_min = sorted(por_prioridade[minimo])

    if hpm_defs is None:
        from .constants import HPM10_DEFS

        hpm_defs = HPM10_DEFS
    hpm = [
        {
            "id": i,
            "rotulo": rot,
            "razao": f"{a}/{b}",
            "prioridade": prioridade(a, b),
        }
        for i, a, b, rot in hpm_defs
    ]
    inv = {str(p["prioridade"]): 0 for p in hpm}
    for p in hpm:
        inv[str(p["prioridade"])] += 1
    empates_hpm = {k: v for k, v in inv.items() if v > 1}
    return {
        "maior_prioridade": str(maximo),
        "menor_prioridade": str(minimo),
        "razoes_que_atingem_maior": atingem_max,
        "razoes_que_atingem_menor": atingem_min,
        "hpm_ordem_decrescente": [
            p["razao"] for p in sorted(hpm, key=lambda p: p["prioridade"], reverse=True)
        ],
        "empates_na_tabela_hpm": empates_hpm,
    }


# ---------------------------------------------------------------------------
# Período de ressincronização
# ---------------------------------------------------------------------------

def periodo_ressinc(f0: float, denominadores: list[int]) -> Fraction:
    """T_sync = lcm(b_i) / f0, em segundos, como fração exata.

    Tese: T = lcm(b)/f0 é o menor T > 0 tal que (a_i/b_i) * f0 * T é inteiro
    para todo canal (a_i, b_i) reduzido — ver RELATORIO_MATEMATICO.md 2.5.
    """
    if not denominadores:
        return Fraction(0)
    return Fraction(lcm(*denominadores)) / Fraction(str(f0))


def analise_ressincronizacao(
    f0_hpm: float = 16384.0,
    f0_d48: float = 6000.0,
    n: int = 16,
    hpm_defs: tuple | None = None,
) -> dict:
    """T_sync da tabela HPM (lcm 60) e do H_N completo (lcm(1..N))."""
    if hpm_defs is None:
        from .constants import HPM10_DEFS

        hpm_defs = HPM10_DEFS
    den_hpm = sorted({b for _, a, b, _ in hpm_defs})
    lcm_hpm = lcm(*den_hpm)
    lcm_cheio = math.lcm(*range(1, n + 1))
    resultado = {
        "hpm": {
            "denominadores": den_hpm,
            "lcm": lcm_hpm,
            "t_sync_f0_16384": str(periodo_ressinc(f0_hpm, den_hpm)),
            "t_sync_f0_16384_s": float(periodo_ressinc(f0_hpm, den_hpm)),
            "t_sync_f0_6000": str(periodo_ressinc(f0_d48, den_hpm)),
            "t_sync_f0_6000_s": float(periodo_ressinc(f0_d48, den_hpm)),
        },
        "hn_cheio": {
            "lcm_1_a_N": lcm_cheio,
            "t_sync_f0_16384_s": float(periodo_ressinc(f0_hpm, list(range(1, n + 1)))),
            "t_sync_f0_6000_s": float(periodo_ressinc(f0_d48, list(range(1, n + 1)))),
        },
    }
    # Propriedade-chave do HPM-D48: T_sync == duração do quadro (480/48000).
    resultado["d48"] = {
        "duracao_quadro_s": Fraction(480, 48000),
        "t_sync_f0_6000_igual_ao_quadro": periodo_ressinc(f0_d48, den_hpm)
        == Fraction(480, 48000),
    }
    return resultado


# ---------------------------------------------------------------------------
# Relatório consolidado M01
# ---------------------------------------------------------------------------

def relatorio(n: int = 16) -> dict:
    """Executa todas as verificações M01 e devolve o dicionário de evidência."""
    h = conjunto_hn(n)
    card_enum = len(h)
    card_formula = cardinalidade_por_formula(n)
    soma_phi = sum(euler_totient(k) for k in range(1, n + 1))
    esp_min, pares_min = espacamento_minimo_hn(n)
    return {
        "modulo": "M01",
        "definicao": f"H_N = {{a/b : 1 <= a, b <= {n}, mdc(a, b) = 1}} (retangular, decisão D2)",
        "cardinalidade": {
            "por_enumeracao": card_enum,
            "por_formula_2soma_phi_menos_1": card_formula,
            "soma_phi_1_a_N": soma_phi,
            "consistente": card_enum == card_formula == 159,
            "valor_esperado": 159,
        },
        "omnigrid": {
            "definicao": "O_N = H_N x {-1, +1}",
            "cardinalidade": 2 * card_enum,
            "valor_esperado": 318,
            "consistente": 2 * card_enum == 318,
        },
        "razoes_reduzidas": {
            "espacamento_minimo": str(Fraction(esp_min)),
            "esperado_1_sobre_N_menos_1": str(Fraction(1, n * (n - 1))),
            "coincide": esp_min == Fraction(1, n * (n - 1)),
            "pares_que_atingem": [[str(r), str(s)] for r, s in pares_min],
            "qtd_pares_minimos": len(pares_min),
            "injetividade_e_simetria": verificacao_injetividade_enderecos(n),
            "contagem_por_denominador": contagem_por_denominador(n),
            "adjacencias_farey": adjacencias_farey(n),
        },
        "prioridade": analise_prioridade(n),
        "ressincronizacao": analise_ressincronizacao(),
    }


def main() -> dict:
    """Ponto de entrada: calcula e grava math01/results/m01_fundamentos.json."""
    rep = relatorio()
    N_RESULTADOS.mkdir(parents=True, exist_ok=True)
    destino = N_RESULTADOS / "m01_fundamentos.json"
    destino.write_text(json.dumps(rep, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"M01: cardinalidade H16 = {rep['cardinalidade']['por_enumeracao']}, "
          f"Omnigrid = {rep['omnigrid']['cardinalidade']}, "
          f"evidencia em {destino}")
    return rep


if __name__ == "__main__":
    main()
