"""Testes M05 — quantização, reconstrução, clipping, resolução, complexidade."""
from __future__ import annotations

import math

import numpy as np

from math01.src import m05_reconstrucao as m05
from math01.src import m02_ortogonalidade as m02
from math01.src import constants as c

BINS = m05.bins_hpm()


def test_goertzel_tom_puro_igual_n_2_por_amplitude():
    for k, amp in zip(BINS, [1.0, 0.3, 0.5, 0.7, 0.9, 0.2, 0.8, 0.4, 0.6, 1.0, 0.1, 0.95]):
        y = m02.tom(c.D48_N, k, amp, 0.0)
        assert abs(m05.goertzel(y, k) - amp * c.D48_N / 2) < 1e-9


def test_goertzel_consistente_com_rfft():
    rng = np.random.default_rng(11)
    y = m02.tom(c.D48_N, 60, 1.0, 0.3) + m02.tom(c.D48_N, 100, 0.5, 1.1)
    mags = m05.rfft_mags(y)
    assert abs(m05.goertzel(y, 60) - mags[60]) < 1e-9
    assert abs(m05.goertzel(y, 100) - mags[100]) < 1e-9
    # bins vizinhos quase vazios (limiar numérico float64)
    assert mags[61] < 1e-10
    assert mags[99] < 1e-10


def test_transmissao_snr_alto_recupera_amplitudes():
    amps = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1]
    res = m05.transmitir_rx(amps, snr_db=40.0, semente=20261213)
    assert res["clipping_tx"] == 0
    assert all(res["presente"])
    assert res["mae"] < 1e-3
    assert res["max_erro"] < 5e-3


def test_transmissao_snr_zero_aumenta_erro():
    amps = [0.5] * 12
    r40 = m05.transmitir_rx(amps, snr_db=40.0, semente=42)
    r0 = m05.transmitir_rx(amps, snr_db=0.0, semente=42)
    assert r0["mae"] > 10 * r40["mae"]
    # mesmo com 0 dB o piso de amplitude (0.1) detectável: canais presentes
    assert sum(r0["presente"]) >= 10


def test_quantizacao_bits_efetivos():
    q = m05.analise_quantizacao()
    # 16 bits físicos, escala /12 => ~11,1 bits na faixa útil [0.1, 1.0]
    assert 11.0 < q["bits_efetivos_amplitude"] < 11.5
    assert abs(q["snr_quantizacao_db_ampa1"] - 75.50662120571792) < 1e-6
    assert abs(q["passo_y"] - 1.0 / c.D48_PCM_MAX) < 1e-18
    assert q["passo_amplitude"] > q["passo_y"]  # divisão pela escala


def test_erro_quantizacao_analitico_coerente():
    std = m05.erro_quantizacao_analitico()
    # piso: std ~ 7,66e-6; MAE esperado = std*sqrt(2/pi) ~ 6,1e-6
    assert abs(std - 7.656817944359971e-06) < 1e-12
    assert std * math.sqrt(2.0 / math.pi) < 1e-5


def test_montecarlo_so_quantizacao_no_piso():
    res = m05.montecarlo_reconstrucao(float("inf"), iteracoes=30)
    assert res["snr_db"].startswith("infinito")
    assert res["mae_media"] < 2e-5
    assert res["max_erro_max"] < 1e-4


def test_montecarlo_erro_cresce_com_snr_menor():
    r30 = m05.montecarlo_reconstrucao(30.0, iteracoes=30)
    r10 = m05.montecarlo_reconstrucao(10.0, iteracoes=30)
    r0 = m05.montecarlo_reconstrucao(0.0, iteracoes=30)
    assert r30["mae_media"] < r10["mae_media"] < r0["mae_media"]


def test_clipping_inexistente_nos_dois_regimes():
    res = m05.analise_clipping()
    for linha in res["pior_caso_por_escala"]:
        assert linha["sem_clipping_por_construcao"] is True
        assert linha["sem_clipping_medido"] is True
    # expansão 61 com a escala fixa de 12 canais satura
    assert res["expansao_61_com_escala_do_design_12"]["clipping"] is True


def test_resolucao_escalar_faixas_declaradas():
    linhas = m05.resolucao_escalar()
    assert len(linhas) == len(c.FAIXAS)
    por_nome = {l["parametro"]: l for l in linhas}
    assert abs(por_nome["pm25"]["passo_valor"] - 0.11414110276619395) < 1e-9
    assert abs(por_nome["carga"]["passo_valor"] - 50.22208521712534) < 1e-6
    assert abs(por_nome["o3"]["passo_valor"] - 9.131288221295516e-05) < 1e-12
    # mesmo número de níveis para todos (mesmo passo de amplitude)
    niveis = {l["niveis"] for l in linhas}
    assert len(niveis) == 1


def test_relacao_snr_combinada_potencias():
    res = m05.relacao_snr()
    linha20 = [l for l in res["linhas"] if l["snr_canal_db"] == 20.0][0]
    comb1 = linha20["por_amplitude"]["A=1.0"]["snr_combinado_db"]
    assert abs(comb1 - 19.999987778582522) < 1e-6
    assert linha20["por_amplitude"]["A=1.0"]["domina"] == "canal"
    # A=0.1: quantização perde 20 dB (55,5 dB), ainda domina? Não: canal 20 dB
    assert linha20["por_amplitude"]["A=0.1"]["domina"] == "canal"


def test_complexidade_crossover():
    res = m05.complexidade_fft_goertzel(repeticoes=50)
    assert res["goertzel_flops"] == 12 * (3 * c.D48_N + 3)
    lo, hi = res["crossover_bins_faixa"]
    assert 3.0 < lo < 5.0
    assert 14.0 < hi < 16.0
    # K=12 dentro da faixa => custos comparáveis em N=480
    assert lo <= 12 <= hi
    assert res["tempo_rapaz_fft_sobre_goertzel"] is not None
