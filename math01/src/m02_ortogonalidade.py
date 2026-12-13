"""M02 — Ortogonalidade do perfil HPM-D48.

Perfil: f0 = 6000 Hz, Fs = 48000 Hz, N = 480 amostras (10 ms), 12 canais,
PCM de 16 bits. k_i = 60 * (a_i/b_i) bin.

Teorema central (demonstração em RELATORIO_MATEMATICO.md, seção 3):
    Seja N >= 2 e 1 <= k, l <= (N-1)/2 inteiros com k != l. Então
        sum_{n=0}^{N-1} sin(2 pi k n / N + phi) * sin(2 pi l n / N + psi) = 0
    exato, para quaisquer fases phi, psi. O auto-produto é N/2.

Evidência computacional:
    - tabela de bins: todos inteiros, distintos, abaixo de Nyquist;
    - matriz de Gram float64: máximo do extra-diagonal normalizado;
    - matriz de Gram com PCM 16 (sem ruído);
    - matriz de Gram com AWGN em vários SNR;
    - limites: Nyquist, resolução espectral, coerência de bins, duração,
      fator de crista, margem de escala.
"""

from __future__ import annotations

import json
import math
from math import gcd
from pathlib import Path

import numpy as np

from . import constants as c

N_RESULTADOS = Path(__file__).resolve().parents[1] / "results"

DOIS_PI = 2.0 * np.pi


# ---------------------------------------------------------------------------
# Tabela de canais no perfil D48
# ---------------------------------------------------------------------------

def tabela_d48() -> list[dict]:
    """Frequência e bin de cada canal HPM 1.0 no perfil HPM-D48.

    O bin é calculado em aritmética inteira: k = 60 * a / b é inteiro se e
    somente se b divide 60 (mdc(a, b) = 1)."""
    linha = []
    for ch_id, a, b, rotulo in c.HPM10_DEFS:
        freq = (a / b) * c.D48_F0
        inteiro = (60 * a) % b == 0
        bin_k = (60 * a) // b if inteiro else None
        linha.append(
            {
                "id": ch_id,
                "rotulo": rotulo,
                "a": a,
                "b": b,
                "razao": f"{a}/{b}",
                "frequencia_hz": freq,
                "bin_exato": bin_k,
                "bin_inteiro": inteiro,
                "abaixo_nyquist": freq < c.D48_NYQUIST,
                "denominador_divide_60": 60 % b == 0,
            }
        )
    return linha


# ---------------------------------------------------------------------------
# Sinais e produtos internos
# ---------------------------------------------------------------------------

def tom(n: int, bin_k: int, amplitude: float = 1.0, fase: float = 0.0) -> np.ndarray:
    """Amostra n do tom: amplitude * sin(2 pi k n / N + fase), n = 0..N-1."""
    n_idx = np.arange(n)
    return amplitude * np.sin(DOIS_PI * bin_k * n_idx / n + fase)


def gram_tons(bins: list[int], n: int, fases: list[float]) -> np.ndarray:
    """Matriz de Gram normalizada dos tons: G[i, j] = <t_i, t_j> / (N/2)."""
    tons = [tom(n, k, 1.0, f) for k, f in zip(bins, fases)]
    norma = n / 2.0
    gram = np.empty((len(bins), len(bins)))
    for i in range(len(bins)):
        for j in range(len(bins)):
            gram[i, j] = float(np.dot(tons[i], tons[j])) / norma
    return gram


def quantizar_pcm(sinal: np.ndarray, escala: float) -> np.ndarray:
    """PCM de 16 bits na escala [-1, 1]: round(s * escala * 32767) / 32767."""
    q = np.rint(sinal * escala * c.D48_PCM_MAX).astype(np.int64)
    q = np.clip(q, -c.D48_PCM_MAX, c.D48_PCM_MAX)
    return q / c.D48_PCM_MAX


def gram_pcm(bins: list[int], n: int, fases: list[float], escala: float) -> np.ndarray:
    """Gram normalizado com cada tom quantizado individualmente em PCM 16."""
    tons = [quantizar_pcm(tom(n, k, 1.0, f), escala) for k, f in zip(bins, fases)]
    gram = np.empty((len(bins), len(bins)))
    for i in range(len(bins)):
        for j in range(len(bins)):
            denom = math.sqrt(float(np.dot(tons[i], tons[i])) * float(np.dot(tons[j], tons[j])))
            gram[i, j] = float(np.dot(tons[i], tons[j])) / denom
    return gram


def gram_awgn(bins: list[int], n: int, fases: list[float], snr_db: float, semente: int) -> np.ndarray:
    """Gram normalizado com AWGN de potência definida sobre a soma dos tons."""
    rng = np.random.default_rng(semente)
    base = np.zeros(n)
    for k, f in zip(bins, fases):
        base += tom(n, k, 1.0, f)
    pot = float(np.mean(base**2))
    sigma = math.sqrt(pot / (10.0 ** (snr_db / 10.0)))
    gram = np.empty((len(bins), len(bins)))
    for i in range(len(bins)):
        ti = tom(n, bins[i], 1.0, fases[i]) + rng.standard_normal(n) * sigma
        for j in range(len(bins)):
            tj = tom(n, bins[j], 1.0, fases[j]) + rng.standard_normal(n) * sigma
            denom = math.sqrt(float(np.dot(ti, ti)) * float(np.dot(tj, tj)))
            gram[i, j] = float(np.dot(ti, tj)) / denom
    return gram


def max_extra_diagonal(gram: np.ndarray) -> float:
    m = np.array(gram, dtype=float)
    idx = ~np.eye(m.shape[0], dtype=bool)
    return float(np.max(np.abs(m[idx])))


# ---------------------------------------------------------------------------
# Quadro composto, clipping e fator de crista
# ---------------------------------------------------------------------------

def quadro_composto(
    amplitudes: list[float],
    escala: float | None = None,
    fases: list[float] | None = None,
) -> dict:
    """Soma dos tons, pico, RMS, fator de crista e contagem de clipping PCM."""
    bins = [l["bin_exato"] for l in tabela_d48()]
    fases = fases if fases is not None else list(c.d48_fases())
    s = np.zeros(c.D48_N)
    for k, a, f in zip(bins, amplitudes, fases):
        s += a * tom(c.D48_N, int(k), 1.0, f)
    escala = escala if escala is not None else c.D48_ESCALA_12
    pcm = np.rint(s * escala * c.D48_PCM_MAX)
    clipping = int(np.sum(np.abs(pcm) > c.D48_PCM_MAX))
    pcm_cortado = np.clip(pcm, -c.D48_PCM_MAX, c.D48_PCM_MAX).astype(np.int64)
    y = pcm_cortado / c.D48_PCM_MAX
    pico = float(np.max(np.abs(y)))
    rms = float(np.sqrt(np.mean(y**2)))
    return {
        "pico_y": pico,
        "pico_dbfs": 20 * math.log10(pico) if pico > 0 else None,
        "rms": rms,
        "fator_crista": pico / rms if rms > 0 else None,
        "clipping_pcm": clipping,
    }


# ---------------------------------------------------------------------------
# Limites do perfil
# ---------------------------------------------------------------------------

def limites_perfil() -> dict:
    """Limites impostos por Nyquist, resolução, coerência e duração."""
    tabela = tabela_d48()
    bins = [l["bin_exato"] for l in tabela]
    distancias = sorted(abs(bi - bj) for i, bi in enumerate(bins) for j, bj in enumerate(bins) if i < j)
    return {
        "nyquist": {
            "limite_hz": c.D48_NYQUIST,
            "maior_frequencia_hz": max(l["frequencia_hz"] for l in tabela),
            "margem_hz": c.D48_NYQUIST - max(l["frequencia_hz"] for l in tabela),
            "toda_abaixo": all(l["abaixo_nyquist"] for l in tabela),
            "condicao_razao": "a/b < Fs/(2*f0) = 4",
        },
        "resolucao_espectral": {
            "delta_f_hz": c.D48_DF,
            "menor_separacao_bins": distancias[0],
            "menor_separacao_hz": distancias[0] * c.D48_DF,
            "pares_mais_proximos": pares_mais_proximos(tabela),
            "nota": "com bins inteiros a ortogonalidade e exata; a resolucao "
            "so limita o decodificador cego (granularidade de 100 Hz) e "
            "tons incoerentes (vazamento).",
        },
        "coerencia_de_bins": {
            "K_f0_N_sobre_Fs": c.D48_F0 * c.D48_N / c.D48_FS,
            "todos_inteiros": all(l["bin_inteiro"] for l in tabela),
            "todos_distintos": len(set(int(b) for b in bins)) == len(bins),
            "todos_denominadores_dividem_60": all(l["denominador_divide_60"] for l in tabela),
        },
        "duracao_quadro": {
            "n_amostras": c.D48_N,
            "duracao_s": c.D48_DURACAO,
            "taxa_de_quadros_por_s": 1.0 / c.D48_DURACAO,
            "valores_por_segundo_12_canais": 12.0 / c.D48_DURACAO,
        },
    }


def pares_mais_proximos(tabela: list[dict], k: int = 3) -> list[dict]:
    """Os k pares de canais mais próximos em frequência (Hz e bins)."""
    pares = []
    for i in range(len(tabela)):
        for j in range(i + 1, len(tabela)):
            sep = abs(tabela[i]["frequencia_hz"] - tabela[j]["frequencia_hz"])
            pares.append(
                {
                    "par": f'{tabela[i]["rotulo"]}x{tabela[j]["rotulo"]}',
                    "separacao_hz": sep,
                    "separacao_bins": sep / c.D48_DF,
                }
            )
    pares.sort(key=lambda p: p["separacao_hz"])
    return pares[:k]


# ---------------------------------------------------------------------------
# Revisita ao quadro incoerente antigo (auditoria de 03/11/2026)
# ---------------------------------------------------------------------------

def quadro_antigo_2048() -> dict:
    """Quadro Live anterior: N=2048, Fs=131072 Hz, f0=16384 Hz (K=256).

    Reproduce a medição da auditoria: 5 canais fora de bin e correlação
    cruzada normalizada máxima ~0,0065 (par CH7-CH8)."""
    n, fs, f0 = 2048, 131072.0, 16384.0
    k = f0 * n / fs  # 256
    fases = list(c.d48_fases())
    bins_frac = [a / b * k for _, a, b, _ in c.HPM10_DEFS]
    fora_de_bin = [
        f'{l["rotulo"]}'
        for l, bf in zip(tabela_d48(), bins_frac)
        if not float(bf).is_integer()
    ]
    # Tons com frequencia exata (ciclos fracionarios): sin(2 pi f t + fase)
    n_idx = np.arange(n)
    t = n_idx / fs
    freqs = [f0 * (a / b) for _, a, b, _ in c.HPM10_DEFS]
    nomes = [l["rotulo"] for l in tabela_d48()]

    def maximo_cruzado(fas):
        tons = [np.sin(DOIS_PI * f * t + fas[i]) for i, f in enumerate(freqs)]
        melhor = 0.0
        par = None
        for i in range(12):
            for j in range(i + 1, 12):
                denom = math.sqrt(float(np.dot(tons[i], tons[i])) * float(np.dot(tons[j], tons[j])))
                v = abs(float(np.dot(tons[i], tons[j])) / denom)
                if v > melhor:
                    melhor, par = v, (nomes[i], nomes[j])
        return melhor, par

    zero, par_zero = maximo_cruzado([0.0] * 12)
    schroeder, par_schroeder = maximo_cruzado(fases)
    return {
        "k": k,
        "canais_fora_de_bin": fora_de_bin,
        "qtd_fora_de_bin": len(fora_de_bin),
        "fase_zero": {
            "max_correlacao_cruzada": float(zero),
            "par_max": list(par_zero),
            "reproduz_auditoria_03_11_2026": abs(zero - 0.0065092544) < 1e-9,
        },
        "fase_schroeder": {
            "max_correlacao_cruzada": float(schroeder),
            "par_max": list(par_schroeder),
        },
    }


# ---------------------------------------------------------------------------
# Relatório consolidado M02
# ---------------------------------------------------------------------------

def relatorio() -> dict:
    tabela = tabela_d48()
    bins = [int(l["bin_exato"]) for l in tabela]
    fases = list(c.d48_fases())
    gram = gram_tons(bins, c.D48_N, fases)
    gram16 = gram_pcm(bins, c.D48_N, fases, c.D48_ESCALA_12)
    awgn = {}
    for snr in (30.0, 20.0, 10.0, 0.0):
        g = gram_awgn(bins, c.D48_N, fases, snr, semente=20261213)
        awgn[f"snr_{int(snr)}_db"] = max_extra_diagonal(g)
    quadro = quadro_composto([1.0] * 12)
    antigo = quadro_antigo_2048()
    return {
        "modulo": "M02",
        "perfil": {
            "f0_hz": c.D48_F0,
            "fs_hz": c.D48_FS,
            "n_amostras": c.D48_N,
            "duracao_s": c.D48_DURACAO,
            "delta_f_hz": c.D48_DF,
            "pcm_bits": c.D48_PCM_BINS,
            "escala_12_canais": c.D48_ESCALA_12,
        },
        "tabela_canais": [
            {**l, "bin_exato": int(l["bin_exato"])} for l in tabela
        ],
        "teorema": {
            "enunciado": "bins inteiros distintos k_i em [1, N/2) => tons ortogonais exatos para quaisquer fases",
            "condicoes_verificadas": {
                "todos_bins_inteiros": all(l["bin_inteiro"] for l in tabela),
                "todos_distintos": len(set(bins)) == len(bins),
                "todos_em_1_a_N_2": all(1 <= b < c.D48_N / 2 for b in bins),
                "soma_maxima_abaixo_N": max(bins) * 2 < c.D48_N,
            },
            "max_extra_diagonal_float64": max_extra_diagonal(gram),
            "max_extra_diagonal_pcm16_sem_ruido": max_extra_diagonal(gram16),
            "auto_diagonal_float64": [float(x) for x in np.diag(gram)],
            "max_extra_diagonal_awgn": awgn,
            "alegacao_painel_1e_minus_10": "vale para a síntese em ponto flutuante sem quantização (condição do teste); com PCM 16 decai para a faixa medida",
        },
        "fases_schroeder": {
            "fases": fases,
            "pior_caso_pico_soma_amplitudes": 12.0,
            "pico_medido_y_todas_amplitudes_1": quadro["pico_y"],
            "pico_dbfs": quadro["pico_dbfs"],
            "fator_crista_medido": quadro["fator_crista"],
            "clipping_pcm": quadro["clipping_pcm"],
        },
        "limites": limites_perfil(),
        "quadro_antigo_2048_revisita": antigo,
    }


def main() -> dict:
    rep = relatorio()
    N_RESULTADOS.mkdir(parents=True, exist_ok=True)
    destino = N_RESULTADOS / "m02_ortogonalidade.json"
    destino.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    t = rep["teorema"]
    print(
        f"M02: max extra-diagonal float64 = {t['max_extra_diagonal_float64']:.3e}, "
        f"pcm16 = {t['max_extra_diagonal_pcm16_sem_ruido']:.3e}, "
        f"clipping = {rep['fases_schroeder']['clipping_pcm']}; "
        f"evidencia em {destino}"
    )
    return rep


if __name__ == "__main__":
    main()
