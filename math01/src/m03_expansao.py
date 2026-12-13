"""M03 — Expansão experimental: quais razões do H16 podem ser usadas simultaneamente.

Pergunta central (sem presumir que 159 razões = 159 canais simultâneos):
dado um perfil (f0, Fs, N), quais razões a/b em H16 formam canais
mutuamente ortogonais e recuperáveis pelo receptor Goertzel?

Teorema (demonstração em RELATORIO_MATEMATICO.md, seção 4):
    Seja K = f0 * N / Fs. Para (a, b) reduzidos, com K inteiro:
        bin(a/b) = K * a / b
    e o canal é simultaneamente utilizável se, e somente se:
        (C1) b | K                      (bin inteiro — coerência)
        (C2) K * a / b < N / 2          (estritamente abaixo de Nyquist)
    A distinctividade dos bins é automática (razões distintas -> valores
    distintos), e k_i + k_j = N é impossível quando todos os bins < N/2.

Classificação de cada razão em H16 para o perfil HPM-D48 (K = 60):
    UTILIZAVEL   — atende C1 e C2 (|C| canais simultâneos);
    ALIAS        — atende C1, viola C2: a frequência dobra sobre um bin
                   inferior (colisão determinística com outro canal);
    NYQUIST_DEG  — bin exatamente N/2 (degenerado: dimensão perdida);
    INCOERENTE   — viola C1: vazamento espectral (Dirichlet), não recuperável
                   por Goertzel em bin inteiro.
"""

from __future__ import annotations

import json
import math
from fractions import Fraction
from pathlib import Path

from . import constants as c
from .m01_fundamentos import conjunto_hn

N_RESULTADOS = Path(__file__).resolve().parents[1] / "results"


def k_do_perfil(f0: float, fs: float, n: int) -> Fraction:
    """K = f0 * N / Fs, exato (f0 e fs tratados como decimais exatos)."""
    return Fraction(f0).limit_denominator(10**9) * n / Fraction(fs).limit_denominator(10**9)


def bin_exato(f0: float, fs: int, n: int, a: int, b: int) -> Fraction:
    """Bin exato K * a / b."""
    k = k_do_perfil(f0, fs, n)
    return k * Fraction(a, b)


def eh_coerente(f0: float, fs: int, n: int, a: int, b: int) -> bool:
    """C1: bin inteiro. Com K inteiro e mdc(a,b)=1: b | K."""
    k = k_do_perfil(f0, fs, n)
    return (k * Fraction(a, b)).denominator == 1


def abaixo_nyquist(f0: float, fs: int, n: int, a: int, b: int) -> bool:
    """C2: K * a/b < N/2, estrito."""
    return bin_exato(f0, fs, n, a, b) < n / 2


def classificar_razao(f0: float, fs: int, n: int, a: int, b: int, bins_util: dict[int, str]) -> tuple[str, int | None, str | None]:
    """Devolve (classe, bin_colisao, canal_colido) para a razão a/b no perfil.

    Classes:
        UTILIZAVEL   — bin inteiro em (0, N/2): canal limpo;
        ALIAS        — bin inteiro acima de Nyquist; dobra sobre bin espelho;
        ALIAS_DC     — dobra para o bin 0 (DC): energia destruída;
        NYQUIST_DEG  — bin exatamente N/2: tom degenerado (meia dimensão);
        INCOERENTE   — bin fracionário: vazamento espectral.
    """
    k = bin_exato(f0, fs, n, a, b)
    if k.denominator != 1:
        return ("INCOERENTE", None, None)
    kv = int(k)
    if kv == n / 2:
        return ("NYQUIST_DEG", None, None)
    if kv < n / 2:
        return ("UTILIZAVEL", kv, None)
    espelho = kv % n
    if espelho > n / 2:
        espelho = n - espelho
    if espelho == 0:
        return ("ALIAS_DC", None, None)
    if espelho == n / 2:
        return ("NYQUIST_DEG", None, None)
    return ("ALIAS", espelho, bins_util.get(espelho))


def classificacao_completa(f0: float = c.D48_F0, fs: float = c.D48_FS, n: int = c.D48_N) -> dict:
    """Classifica as 159 razões do H16 no perfil (f0, fs, n)."""
    bins_util: dict[int, str] = {}
    linhas = []
    for razao in sorted(conjunto_hn(c.H_N), key=lambda f: f):
        a, b = razao.numerator, razao.denominator
        classe, colisao, dono = classificar_razao(f0, fs, n, a, b, bins_util)
        if classe == "UTILIZAVEL":
            bins_util[colisao] = f"{a}/{b}"
        linhas.append(
            {
                "razao": f"{a}/{b}",
                "a": a,
                "b": b,
                "classe": classe,
                "bin": int(bin_exato(f0, fs, n, a, b)) if bin_exato(f0, fs, n, a, b).denominator == 1 else None,
                "colisao_bin": colisao,
                "colisao_com": dono,
            }
        )
    por_classe = {cl: [l for l in linhas if l["classe"] == cl] for cl in
                  ("UTILIZAVEL", "ALIAS", "ALIAS_DC", "NYQUIST_DEG", "INCOERENTE")}
    hpm12 = [f"{a}/{b}" for _, a, b, _ in c.HPM10_DEFS]
    hpm12_ok = all(r in {u["razao"] for u in por_classe["UTILIZAVEL"]} for r in hpm12)
    return {
        "perfil": {"f0": f0, "fs": fs, "n": n, "K": str(k_do_perfil(f0, fs, n))},
        "total_h16": len(linhas),
        "qtd_utilizaveis": len(por_classe["UTILIZAVEL"]),
        "qtd_alias": len(por_classe["ALIAS"]),
        "qtd_alias_dc": len(por_classe["ALIAS_DC"]),
        "qtd_nyquist_degenerados": len(por_classe["NYQUIST_DEG"]),
        "qtd_incoerentes": len(por_classe["INCOERENTE"]),
        "hpm12_contido_no_utilizavel": hpm12_ok,
        "utilizaveis": sorted(por_classe["UTILIZAVEL"], key=lambda l: l["bin"]),
        "alias": por_classe["ALIAS"],
        "alias_dc": por_classe["ALIAS_DC"],
        "nyquist_degenerados": por_classe["NYQUIST_DEG"],
    }


# ---------------------------------------------------------------------------
# Varredura de parâmetros: K = 60 * m  (Fs = 48 kHz, f0 = 6 kHz)
# ---------------------------------------------------------------------------

def varredura_paracteristica(f0: float = c.D48_F0, fs: float = c.D48_FS,
                             ms: tuple[int, ...] = (1, 2, 3, 4, 5, 6, 8, 10, 12, 20, 30, 60, 12012)) -> list[dict]:
    """Para cada m, N = 480m: canal coherente cresce com os denominadores
    que passam a dividir K = 60m; a duração do quadro cresce na mesma razão."""
    linhas = []
    for m in ms:
        k = 60 * m
        n = 480 * m
        novos_denominadores = [b for b in range(1, c.H_N + 1) if k % b == 0]
        utilizaveis = []
        for razao in sorted(conjunto_hn(c.H_N), key=lambda f: f):
            a, b = razao.numerator, razao.denominator
            if k % b == 0 and Fraction(k * a, b) < Fraction(n, 2):
                utilizaveis.append((f"{a}/{b}", int(k * a // b)))
        linhas.append(
            {
                "m": m,
                "K": k,
                "n_amostras": n,
                "duracao_ms": 10.0 * m,
                "denominadores_coerentes": novos_denominadores,
                "qtd_canais_coerentes_e_admissiveis": len(utilizaveis),
                "canais": [u[0] for u in sorted(utilizaveis, key=lambda u: u[1])],
            }
        )
    return linhas


def nyquist_sobre_f0(fs: float = c.D48_FS, f0s: tuple[float, ...] = (6000.0, 3000.0, 1500.0)) -> list[dict]:
    """Quantas razões de H16 cabem abaixo de Nyquist se f0 muda (K=720720)."""
    linhas = []
    for f0 in f0s:
        teto = fs / (2.0 * f0)  # a/b < teto
        conte = sum(1 for r in conjunto_hn(c.H_N) if r < Fraction(str(teto)))
        linhas.append({"f0": f0, "teto_a_sobre_b": str(Fraction(str(teto))), "razoes_abais_nyquist": conte})
    return linhas


# ---------------------------------------------------------------------------
# Amplitude / escala PCM no regime expandido
# ---------------------------------------------------------------------------

def escala_sem_clipping(m_tons: int) -> float:
    """Escala que garante sem clipping por construção: pico <= 10**(-1/20)."""
    return 10.0 ** (-1.0 / 20.0) / m_tons


def perdas_de_resolucao(m_tons: int) -> dict:
    """Perda relativa ao design de 12 canais ao aumentar o número de tons."""
    escala = escala_sem_clipping(m_tons)
    return {
        "m_tons": m_tons,
        "escala_sem_clipping": escala,
        "perda_vs_12_canais_db": 20.0 * math.log10(m_tons / 12.0),
        "qtd_passos_amplitude_na_faixa_util": 0.9 * c.D48_PCM_MAX * escala,
    }


# ---------------------------------------------------------------------------
# Relatório consolidado M03
# ---------------------------------------------------------------------------

def relatorio() -> dict:
    d48 = classificacao_completa()
    varredura = varredura_paracteristica()
    completa = [l for l in varredura if l["m"] == 12012]
    return {
        "modulo": "M03",
        "teorema": {
            "C1_coerencia": "b | K, com K = f0*N/Fs inteiro (mdc(a,b)=1)",
            "C2_nyquist": "K*a/b < N/2 (estrito)",
            "distinctividade": "automática: razões distintas dão bins distintos em (0, N/2)",
            "suficiente_e_necessario": "C1 e C2 são necessárias e suficientes para uso simultâneo recuperável por Goertzel em bins inteiros",
        },
        "perfil_d48": {k: d48[k] for k in ("perfil", "total_h16", "qtd_utilizaveis", "qtd_alias", "qtd_alias_dc", "qtd_nyquist_degenerados", "qtd_incoerentes", "hpm12_contido_no_utilizavel")},
        "canais_coerentes_d48": [
            {"razao": u["razao"], "bin": u["bin"]} for u in d48["utilizaveis"]
        ],
        "colissoes_de_alias": [
            {"razao": l["razao"], "bin_folding": l["colisao_bin"], "canal_colido": l["colisao_com"]}
            for l in d48["alias"]
        ],
        "alias_para_dc": [l["razao"] for l in d48["alias_dc"]],
        "varredura_K_60m": varredura,
        "quadro_totalmente_coerente": {
            "K": 720720,
            "nota": "K = lcm(1..16): todos os 159 denominadores coherem; a duração vira o próprio período de ressincronização",
            "linhas": completa,
        },
        "nyquist_variando_f0": nyquist_sobre_f0(),
        "expansao_12_para_61": {
            "canais_12_escala_12": c.D48_ESCALA_12,
            "canais_61_escala_61": escala_sem_clipping(61),
            "perda_resolucao_db": perdas_de_resolucao(61)["perda_vs_12_canais_db"],
            "perda": "cada tom a mais custa 20 log10(m/12) dB de escala => menos passos de amplitude",
        },
    }


def main() -> dict:
    rep = relatorio()
    N_RESULTADOS.mkdir(parents=True, exist_ok=True)
    destino = N_RESULTADOS / "m03_expansao.json"
    destino.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"M03: D48 -> {rep['perfil_d48']['qtd_utilizaveis']} utilizaveis / "
        f"{rep['perfil_d48']['qtd_alias']} alias / "
        f"{rep['perfil_d48']['qtd_incoerentes']} incoerentes; "
        f"evidencia em {destino}"
    )
    return rep


if __name__ == "__main__":
    main()
