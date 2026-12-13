"""M05 — Reconstrução: quantização, clipping, SNR, resolução escalar, FFT/Goertzel.

Cadeia reproduzida ponto a ponto (protocolo.ts):
    s  = Σ A_i sin(2π (a_i/b_i) f0 t + φ_i),  t = i·duração/N
    y  = clip(round(s · ESCALA · 32767)) / 32767          (PCM 16 bits)
    r  = y + σ·g,  σ = sqrt(PS / 10^(SNR/10))             (AWGN, semente fixa)
    A_i = 2·|Goertzel(r, k_i)| / N / ESCALA               (receptor HPM)

Grandesza analisadas:
    - erro de quantização (piso, sem ruído);
    - erro de reconstrução de amplitude (quantização + ruído);
    - clipping de TX por construção e no regime expandido;
    - SNR de quantização e SNR combinado;
    - resolução de valores escalares por parâmetro (faixas declaradas);
    - complexidade FFT vs Goertzel (flops e tempo de parede).
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np

from . import constants as c
from .m02_ortogonalidade import tabela_d48, tom

N_RESULTADOS = Path(__file__).resolve().parents[1] / "results"
SEMENTE = 20261213
DOIS_PI = 2.0 * np.pi


# ---------------------------------------------------------------------------
# Goertzel (espelho de protocolo.ts::goertzel)
# ---------------------------------------------------------------------------

def goertzel(y: np.ndarray, k: int) -> float:
    n = len(y)
    w = DOIS_PI * k / n
    cc = 2.0 * math.cos(w)
    s1 = s2 = 0.0
    for v in y:
        s0 = v + cc * s1 - s2
        s2 = s1
        s1 = s0
    re = s1 - s2 * math.cos(w)
    im = s2 * math.sin(w)
    return math.hypot(re, im)


def rfft_mags(y: np.ndarray) -> np.ndarray:
    return np.abs(np.fft.rfft(y))


# ---------------------------------------------------------------------------
# Transmissão / recepção
# ---------------------------------------------------------------------------

def bins_hpm() -> list[int]:
    return [l["bin_exato"] for l in tabela_d48()]


def sintetizar(amplitudes: list[float], fases: list[float] | None = None,
               escala: float | None = None) -> tuple[np.ndarray, int]:
    """s (antes do PCM) e contagem de canais ativos."""
    fases = fases if fases is not None else list(c.d48_fases())
    bs = bins_hpm()
    s = np.zeros(c.D48_N)
    for k, a, f in zip(bs, amplitudes, fases):
        if a > 0:
            s += a * tom(c.D48_N, k, 1.0, f)
    return s, sum(1 for a in amplitudes if a > 0)


def transmitir_rx(amplitudes: list[float], snr_db: float, semente: int,
                  escala: float | None = None, fases: list[float] | None = None) -> dict:
    """PCM + AWGN + recepção Goertzel. Devolve amplitudes recuperadas e métricas."""
    escala = escala if escala is not None else c.D48_ESCALA_12
    s, nativos = sintetizar(amplitudes, fases, escala)
    pcm = np.rint(s * escala * c.D48_PCM_MAX)
    clipping_tx = int(np.sum(np.abs(pcm) > c.D48_PCM_MAX))
    y = np.clip(pcm, -c.D48_PCM_MAX, c.D48_PCM_MAX) / c.D48_PCM_MAX
    ps = float(np.mean(y**2))
    rng = np.random.default_rng(semente)
    sigma = math.sqrt(ps / (10.0 ** (snr_db / 10.0))) if ps > 0 else 0.0
    r = y + sigma * rng.standard_normal(c.D48_N)
    clipping_rx = int(np.sum(np.abs(r) > 1.0))

    bs = bins_hpm()
    amp = [2.0 * goertzel(r, k) / c.D48_N / escala for k in bs]
    presente = [a >= c.LIMIAR_PRESENCA for a in amp]

    err = [abs(amp[i] - amplitudes[i]) for i in range(len(bs)) if amplitudes[i] > 0 and presente[i]]
    return {
        "amplitudes": amp,
        "presente": presente,
        "clipping_tx": clipping_tx,
        "clipping_rx": clipping_rx,
        "sigma": sigma,
        "ps": ps,
        "nativos": nativos,
        "erro_amplitudes": err,
        "mae": float(np.mean(err)) if err else None,
        "max_erro": float(np.max(err)) if err else None,
    }


# ---------------------------------------------------------------------------
# Quantização (piso, sem ruído)
# ---------------------------------------------------------------------------

def analise_quantizacao(escala: float | None = None) -> dict:
    """Erro de quantização PCM 16 no domínio da amplitude recuperada."""
    escala = escala if escala is not None else c.D48_ESCALA_12
    passo_y = 1.0 / c.D48_PCM_MAX
    passo_amp = passo_y / escala
    sigma_q = passo_y / math.sqrt(12.0)
    # Amplitude útil [0.1, 1.0]: quantos níveis distintos caem nessa faixa?
    niveis = 0.9 / passo_amp
    bits = math.log2(niveis)
    # SQNR de um tom de amplitude 1.0 em pleno alcance do canal (no domínio y)
    snr_q_full = 10.0 * math.log10((1.0 * escala) ** 2 / (2.0 * sigma_q**2))
    return {
        "passo_y": passo_y,
        "passo_amplitude": passo_amp,
        "sigma_quantizacao_y": sigma_q,
        "niveis_amplitude_faixa_util": niveis,
        "bits_efetivos_amplitude": bits,
        "snr_quantizacao_db_ampa1": snr_q_full,
        "nota": "a escala /12 reduz a resolução efetiva: 16 bits viram ~11 bits por canal",
    }


# ---------------------------------------------------------------------------
# Reconstrução (Monte Carlo)
# ---------------------------------------------------------------------------

def erro_quantizacao_analitico(escala: float | None = None) -> float:
    """Desvio-padrão previsto do erro de amplitude apenas por quantização.

    A_hat = 2|X[k]|/(N·escala); o erro do bin por ruído branco de variância
    sigma_q² tem variância N·sigma_q²/2 por parte real, logo
    std(dA) = (2/(N·escala))·sqrt(N·sigma_q²/2) = sqrt(2)·sigma_q/(escala·sqrt(N)).
    """
    escala = escala if escala is not None else c.D48_ESCALA_12
    sigma_q = (1.0 / c.D48_PCM_MAX) / math.sqrt(12.0)
    return math.sqrt(2.0) * sigma_q / (escala * math.sqrt(c.D48_N))


def montecarlo_reconstrucao(snr_db: float, iteracoes: int = 200,
                            escala: float | None = None, semente_extra: int = 0) -> dict:
    """Amplitudes aleatórias em [0.1, 1.0], os 12 canais presentes."""
    rng = np.random.default_rng(SEMENTE + semente_extra)
    somas = []
    maxerr = []
    for it in range(iteracoes):
        amps = [0.1 + 0.9 * rng.random() for _ in range(12)]
        res = transmitir_rx(amps, snr_db, semente=SEMENTE + it, escala=escala)
        if res["mae"] is not None:
            somas.append(res["mae"])
            maxerr.append(res["max_erro"])
    rotulo = "infinito (só quantização)" if math.isinf(snr_db) else f"{snr_db:.0f} dB"
    return {
        "snr_db": rotulo,
        "iteracoes": iteracoes,
        "mae_media": float(np.mean(somas)),
        "mae_max": float(np.max(somas)),
        "max_erro_max": float(np.max(maxerr)),
    }


# ---------------------------------------------------------------------------
# Clipping (design atual vs regime expandido)
# ---------------------------------------------------------------------------

def analise_clipping() -> dict:
    """Pior caso (todos os tons = 1.0) para o design 12 e a expansão 61.

    Garantia por construção (desigualdade triangular): |s[n]| <= m (soma das
    amplitudes) => |y| <= m * escala_m = 10**(-1/20) < 1, sem clipping."""
    from .m03_expansao import classificacao_completa

    util = classificacao_completa()["utilizaveis"]
    linhas = []
    for m, rotulo in ((12, "design_atual_12"), (61, "expansao_61")):
        escala = c.D48_ESCALA_12 if m == 12 else 10.0 ** (-1.0 / 20.0) / m
        s = np.zeros(c.D48_N)
        for u in util[:m]:
            s += tom(c.D48_N, u["bin"], 1.0, 0.0)
        pico_s = float(np.max(np.abs(s)))
        limite_triangular = m * escala  # cota teórica (pior caso absoluto)
        linhas.append(
            {
                "rotulo": rotulo,
                "m_tons": m,
                "escala": escala,
                "pico_s_medido": pico_s,
                "limite_triangular_y": limite_triangular,
                "pico_y_medido": pico_s * escala,
                "pico_pcm_medido": pico_s * escala * c.D48_PCM_MAX,
                "sem_clipping_por_construcao": limite_triangular <= 10.0 ** (-1.0 / 20.0) + 1e-15,
                "sem_clipping_medido": pico_s * escala * c.D48_PCM_MAX <= c.D48_PCM_MAX,
            }
        )
    # E o que acontece se usar a escala do design-12 com 61 tons?
    s61 = np.zeros(c.D48_N)
    for u in util[:61]:
        s61 += tom(c.D48_N, u["bin"], 1.0, 0.0)
    pico61_12 = float(np.max(np.abs(s61))) * c.D48_ESCALA_12
    return {
        "pior_caso_por_escala": linhas,
        "expansao_61_com_escala_do_design_12": {
            "pico_y": pico61_12,
            "clipping": pico61_12 > 1.0,
            "nota": "a escala fixa de 12 canais satura ao expandir; exige re-escala 10**(-1/20)/m",
        },
    }


# ---------------------------------------------------------------------------
# Resolução de valores escalares (faixas declaradas)
# ---------------------------------------------------------------------------

def resolucao_escalar(escala: float | None = None) -> list[dict]:
    """Mínimo passo de valor por parâmetro, dado o piso de quantização."""
    q = analise_quantizacao(escala)
    passo_amp = q["passo_amplitude"]
    linhas = []
    for nome, f in c.FAIXAS.items():
        faixa = f["max"] - f["min"]
        passo_valor = (passo_amp / 0.9) * faixa
        linhas.append(
            {
                "parametro": nome,
                "unidade": f["unidade"],
                "faixa": faixa,
                "passo_valor": passo_valor,
                "niveis": faixa / passo_valor if passo_valor > 0 else None,
            }
        )
    return linhas


# ---------------------------------------------------------------------------
# Relação sinal-ruído combinada
# ---------------------------------------------------------------------------

def relacao_snr() -> dict:
    """Soma de potências: 1/SNR_comb = 1/SNR_quant + 1/SNR_canal.

    O piso de quantização depende da amplitude do canal (SNR_q(A) =
    SNR_q(A=1) - 20 log10(1/A)); o canal soma em potência."""
    snr_q_a1 = analise_quantizacao()["snr_quantizacao_db_ampa1"]
    linhas = []
    for snr_ch in (30.0, 20.0, 10.0, 0.0):
        linha = {"snr_canal_db": snr_ch, "por_amplitude": {}}
        for a_amp in (1.0, 0.1):
            snr_q = snr_q_a1 - 20.0 * math.log10(1.0 / a_amp)
            soma = 10.0 ** (-snr_q / 10.0) + 10.0 ** (-snr_ch / 10.0)
            snr_comb = -10.0 * math.log10(soma)
            linha["por_amplitude"][f"A={a_amp}"] = {
                "snr_quantizacao_db": snr_q,
                "snr_combinado_db": snr_comb,
                "domina": "quantizacao" if snr_q < snr_ch else "canal",
            }
        linhas.append(linha)
    return {
        "snr_quantizacao_ampa1_db": snr_q_a1,
        "linhas": linhas,
        "nota": "no SNR operacional (20 dB) o ruído do canal domina para toda amplitude do piso ao teto; "
        "a quantização só domina acima de ~55 dB (canal de menor amplitude)",
    }


# ---------------------------------------------------------------------------
# Complexidade FFT vs Goertzel
# ---------------------------------------------------------------------------

def complexidade_fft_goertzel(repeticoes: int = 200) -> dict:
    """Flops teóricos e tempo de parede (leve: N=480, K=12).

    Goertzel (implementação do protocolo, escalar): por amostra,
    s0 = y + c·s1 − s2 => 1 multiplicação + 2 adições; finalização
    re = s1 − s2·cos(w), im = s2·sin(w) => 3 flops. Total: 3N + 3 por bin.

    FFT (rfft real, pocketfft): c·N·log2(N) flops reais, c depende da
    implementação (faixa usual 1.25 a 5); usa o valor médio 2.5 na cota.
    """
    n = c.D48_N
    k = 12
    goertzel_flops = k * (3 * n + 3)
    fft_flops_faixa = (1.25 * n * math.log2(n), 5.0 * n * math.log2(n))
    # Crossover: K·(3N) = c·N·log2(N) => K* = c·log2(N)/3
    k_crossover = (1.25 * math.log2(n) / 3.0, 5.0 * math.log2(n) / 3.0)

    y = np.zeros(n)
    for kk in bins_hpm():
        y += tom(n, kk, 1.0, 0.0)

    for _ in range(50):  # aquecimento (cache de planos do pocketfft)
        rfft_mags(y)
    t0 = time.perf_counter()
    for _ in range(repeticoes):
        rfft_mags(y)
    t_fft = (time.perf_counter() - t0) / repeticoes

    t0 = time.perf_counter()
    for _ in range(repeticoes):
        for kk in bins_hpm():
            goertzel(y, kk)
    t_gor = (time.perf_counter() - t0) / repeticoes

    return {
        "n_amostras": n,
        "k_bins": k,
        "goertzel_flops": goertzel_flops,
        "fft_flops_faixa": list(fft_flops_faixa),
        "crossover_bins_faixa": list(k_crossover),
        "tempo_fft_s": t_fft,
        "tempo_goertzel_escalar_s": t_gor,
        "tempo_rapaz_fft_sobre_goertzel": t_fft / t_gor if t_gor > 0 else None,
        "nota_justa": "o tempo de parede compara rfft em C otimizado (numpy) contra Goertzel em loop "
        "escalar (espelho do TS); flops teóricos dão a comparação limpa",
        "conclusao": "K=12 fica dentro da faixa de crossover em N=480: os custos sao comparaveis; "
        "Goertzel escala como O(KN) com memoria O(1) e ganha para N grandes ou K muito menor que log2(N)",
    }


# ---------------------------------------------------------------------------
# Relatório consolidado M05
# ---------------------------------------------------------------------------

def relatorio() -> dict:
    q = analise_quantizacao()
    clip = analise_clipping()
    mc = [
        montecarlo_reconstrucao(np.inf, semente_extra=1),
        montecarlo_reconstrucao(30.0, semente_extra=2),
        montecarlo_reconstrucao(20.0, semente_extra=3),
        montecarlo_reconstrucao(10.0, semente_extra=4),
        montecarlo_reconstrucao(0.0, semente_extra=5),
    ]
    std_analitico = erro_quantizacao_analitico()
    # |N(0, s²)| tem média s·sqrt(2/pi)
    mae_esperada = std_analitico * math.sqrt(2.0 / math.pi)
    return {
        "modulo": "M05",
        "semente": SEMENTE,
        "quantizacao": q,
        "reconstrucao_analitica": {
            "std_erro_quantizacao": std_analitico,
            "mae_esperada_erro_quantizacao": mae_esperada,
            "nota": "erro de amplitude ~ N(0, std²) sob quantização branca; MAE = std·sqrt(2/pi)",
        },
        "relacao_snr_combinada": relacao_snr(),
        "reconstrucao_montecarlo": mc,
        "clipping": clip,
        "resolucao_escalares": resolucao_escalar(),
        "complexidade": complexidade_fft_goertzel(),
        "nota_snr": "SNR infinito = só quantização (piso). O piso de quantização define o menor erro alcançável sem ruído.",
    }


def main() -> dict:
    rep = relatorio()
    N_RESULTADOS.mkdir(parents=True, exist_ok=True)
    destino = N_RESULTADOS / "m05_reconstrucao.json"
    destino.write_text(json.dumps(rep, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    q = rep["quantizacao"]
    inf = rep["reconstrucao_montecarlo"][0]
    cr = rep["complexidade"]["crossover_bins_faixa"]
    print(
        f"M05: bits_efetivos={q['bits_efetivos_amplitude']:.2f}, "
        f"MAE_somente_quant={inf['mae_media']:.3e}, "
        f"crossover_bins=[{cr[0]:.1f}..{cr[1]:.1f}]; "
        f"evidencia em {destino}"
    )
    return rep


if __name__ == "__main__":
    main()
