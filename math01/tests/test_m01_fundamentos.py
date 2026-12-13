"""Testes M01 — fundamentos: |H16|, Omnigrid, espaçamento, prioridade, T_sync."""
from __future__ import annotations

import math
from fractions import Fraction

from math01.src import m01_fundamentos as m01
from math01.src import constants as c


def test_cardinalidade_h16_por_enumeracao():
    h = m01.conjunto_hn(16)
    assert len(h) == 159


def test_cardinalidade_por_formula_e_soma_phi():
    assert m01.cardinalidade_por_formula(16) == 159
    soma_phi = sum(m01.euler_totient(k) for k in range(1, 17))
    assert soma_phi == 80
    assert 2 * soma_phi - 1 == 159


def test_todas_razoes_reduzidas_e_no_intervalo():
    for r in m01.conjunto_hn(16):
        assert 1 <= r.numerator <= 16
        assert 1 <= r.denominator <= 16
        assert math.gcd(r.numerator, r.denominator) == 1


def test_omnigrid_318_enderecos_unicos():
    grade = m01.omnigrid_2d(16)
    assert len(grade) == 318
    assert all(g["polaridade"] in (-1, 1) for g in grade)
    assert len({g["endereco"] for g in grade}) == 318
    # simetria r <-> 1/r
    h = m01.conjunto_hn(16)
    assert all(Fraction(1, r) in h for r in h)


def test_espacamento_minimo_1_sobre_240():
    minimo, pares = m01.espacamento_minimo_hn(16)
    assert minimo == Fraction(1, 16 * 15)
    assert len(pares) >= 1
    for r, s in pares:
        assert s - r == Fraction(1, 240)


def test_contagem_por_denominador_particao():
    res = m01.contagem_por_denominador(16)
    # partição por denominador exato soma |H16|
    assert res["soma"] == 159
    assert res["particao_conferida_com_cardinalidade"] is True
    # para b = N = 16, o valor é phi(16) = 8
    assert res["caso_b_igual_n_igual_phi"] is True
    assert res["por_denominador"]["16"] == m01.euler_totient(16)
    # retangular: b=1 conta todos os a em [1,16] (não é phi(1)=1)
    assert res["por_denominador"]["1"] == 16


def test_adjacencias_farey_sem_incoerencias():
    res = m01.adjacencias_farey(16)
    assert res["incoerentes"] == []
    assert res["total_vizinhos"] == 158
    assert res["vizinhos_farey_k_1"] >= 1


def test_prioridade_faixa_e_hpm():
    res = m01.analise_prioridade(16)
    assert res["maior_prioridade"] == "1/2"  # 1/(1+1)
    assert res["menor_prioridade"] == "1/31"  # 15/16 ou 16/15: 1/(15+16)
    assert res["empates_na_tabela_hpm"]  # ex.: 1/1 e ... (mesma soma a+b)


def test_periodo_ressincronizacao_hpm():
    res = m01.analise_ressincronizacao()
    # HPM: denominadores {1,2,3,4,5} -> lcm = 60
    assert res["hpm"]["lcm"] == 60
    assert math.isclose(res["hpm"]["t_sync_f0_16384_s"], 60.0 / 16384.0, rel_tol=1e-15)
    # H16 completo: lcm(1..16) = 720720
    assert res["hn_cheio"]["lcm_1_a_N"] == 720720
    assert math.isclose(res["hn_cheio"]["t_sync_f0_16384_s"], 720720.0 / 16384.0, rel_tol=1e-15)


def test_d48_tsync_igual_duracao_do_quadro():
    res = m01.analise_ressincronizacao()
    # 60 / 6000 Hz = 0,01 s = duração exata do quadro HPM-D48
    assert res["d48"]["t_sync_f0_6000_igual_ao_quadro"] is True
    assert math.isclose(float(m01.periodo_ressinc(6000.0, [1, 2, 3, 4, 5])), c.D48_DURACAO, rel_tol=1e-15)


def test_relatorio_consistente():
    rep = m01.relatorio()
    assert rep["cardinalidade"]["consistente"] is True
    assert rep["omnigrid"]["consistente"] is True
    assert rep["razoes_reduzidas"]["coincide"] is True
    assert rep["razoes_reduzidas"]["espacamento_minimo"] == "1/240"
    assert rep["razoes_reduzidas"]["injetividade_e_simetria"]["enderecos_unicos"] is True
