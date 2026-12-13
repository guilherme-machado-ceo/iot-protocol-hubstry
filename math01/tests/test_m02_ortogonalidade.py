"""Testes M02 — ortogonalidade, limites do perfil e revisita ao quadro antigo."""
from __future__ import annotations

import numpy as np

from math01.src import m02_ortogonalidade as m02
from math01.src import constants as c

BINS_ESPERADOS = [60, 120, 90, 80, 75, 180, 100, 105, 84, 96, 150, 140]


def test_tabela_d48_bins_inteiros_esperados():
    tabela = m02.tabela_d48()
    assert len(tabela) == 12
    bins = [l["bin_exato"] for l in tabela]
    assert bins == BINS_ESPERADOS
    assert all(l["bin_inteiro"] for l in tabela)
    assert all(l["denominador_divide_60"] for l in tabela)
    assert all(l["abaixo_nyquist"] for l in tabela)


def test_frequencias_da_tabela():
    tabela = m02.tabela_d48()
    freqs = [l["frequencia_hz"] for l in tabela]
    assert max(freqs) == 18000.0  # CH6 (3/1)
    assert min(freqs) == 6000.0   # CH1 (1/1)
    for l in tabela:
        assert l["frequencia_hz"] == l["bin_exato"] * c.D48_DF


def test_tom_amplitude_e_ortogonalidade_exata_float64():
    bins = BINS_ESPERADOS
    fases = list(c.d48_fases())
    g = m02.gram_tons(bins, c.D48_N, fases)
    assert np.allclose(np.diag(g), 1.0, atol=1e-12)
    assert m02.max_extra_diagonal(g) < 1e-12


def test_ortogonalidade_com_quaisquer_fases():
    # ortogonalidade não depende das fases (bins inteiros distintos)
    fases_ale = [float(x) for x in np.random.default_rng(7).random(12) * 6.28]
    g = m02.gram_tons(BINS_ESPERADOS, c.D48_N, fases_ale)
    assert m02.max_extra_diagonal(g) < 1e-12


def test_pcm16_sem_ruido_mantem_coerencia():
    g = m02.gram_pcm(BINS_ESPERADOS, c.D48_N, list(c.d48_fases()), c.D48_ESCALA_12)
    assert m02.max_extra_diagonal(g) < 1e-3


def test_awgn_degrada_mas_mantem_acima_do_limiar():
    fases = list(c.d48_fases())
    g20 = m02.gram_awgn(BINS_ESPERADOS, c.D48_N, fases, 20.0, semente=20261213)
    g0 = m02.gram_awgn(BINS_ESPERADOS, c.D48_N, fases, 0.0, semente=20261213)
    # máximos medidos (semente fixa): 20 dB -> 0,0558; 0 dB -> 0,1479
    assert m02.max_extra_diagonal(g20) < 0.08
    assert m02.max_extra_diagonal(g0) < 0.20
    assert m02.max_extra_diagonal(g20) < m02.max_extra_diagonal(g0)


def test_quantizar_pcm_deterministico_e_limitado():
    t = m02.tom(c.D48_N, 60, 1.0, 0.4)
    q = m02.quantizar_pcm(t, c.D48_ESCALA_12)
    assert q.shape == (c.D48_N,)
    assert np.max(np.abs(q)) <= 1.0
    q2 = m02.quantizar_pcm(t, c.D48_ESCALA_12)
    assert np.array_equal(q, q2)


def test_limites_perfil_nyquist_e_resolucao():
    lim = m02.limites_perfil()
    assert lim["nyquist"]["toda_abaixo"] is True
    assert lim["nyquist"]["maior_frequencia_hz"] == 18000.0
    assert lim["resolucao_espectral"]["menor_separacao_bins"] == 4
    assert lim["resolucao_espectral"]["menor_separacao_hz"] == 400.0
    assert lim["coerencia_de_bins"]["todos_inteiros"] is True
    assert lim["coerencia_de_bins"]["todos_distintos"] is True
    assert lim["duracao_quadro"]["taxa_de_quadros_por_s"] == 100.0


def test_quadro_composto_sem_clipping_e_crista():
    q = m02.quadro_composto([1.0] * 12)
    assert q["clipping_pcm"] == 0
    assert q["pico_y"] < 1.0
    assert q["fator_crista"] > 1.0
    # desigualdade triangular: pico da soma de 12 tons de amplitude 1 <= 12
    assert q["pico_y"] / c.D48_ESCALA_12 <= 12.0 + 1e-9


def test_quadro_antigo_reproduz_auditoria():
    antigo = m02.quadro_antigo_2048()
    assert antigo["qtd_fora_de_bin"] == 5
    assert antigo["fase_zero"]["reproduz_auditoria_03_11_2026"] is True
    assert abs(antigo["fase_zero"]["max_correlacao_cruzada"] - 0.0065092544) < 1e-9
    assert antigo["fase_zero"]["par_max"] == ["CH7", "CH8"]
    # achado: no quadro antigo (incoerente), as fases de Schroeder PIORAM o
    # pior par (0,0127 > 0,0065): Schroeder foi projetado para o D48, não
    # para o quadro 2048 incoerente
    assert antigo["fase_schroeder"]["max_correlacao_cruzada"] > antigo["fase_zero"]["max_correlacao_cruzada"]


def test_relatorio_consistente():
    rep = m02.relatorio()
    conds = rep["teorema"]["condicoes_verificadas"]
    assert all(conds.values())
    assert rep["teorema"]["max_extra_diagonal_float64"] < 1e-12
    assert rep["teorema"]["max_extra_diagonal_pcm16_sem_ruido"] < 1e-3
    assert rep["fases_schroeder"]["clipping_pcm"] == 0
    assert rep["perfil"]["delta_f_hz"] == 100.0
