"""Testes M03 — teorema de expansão (C1/C2), classificação das 159 razões."""
from __future__ import annotations

from fractions import Fraction

from math01.src import m03_expansao as m03
from math01.src import constants as c

F0, FS, N = c.D48_F0, c.D48_FS, c.D48_N  # 6000 Hz, 48000 Hz, 480


def test_k_do_perfil_igual_60():
    assert m03.k_do_perfil(F0, FS, N) == Fraction(60)


def test_coerencia_c1_divisibilidade():
    # b | 60  <=>  bin inteiro (mdc(a,b)=1)
    assert m03.eh_coerente(F0, FS, N, 3, 2) is True    # 90
    assert m03.eh_coerente(F0, FS, N, 5, 4) is True    # 75
    assert m03.eh_coerente(F0, FS, N, 1, 7) is False   # 60/7
    assert m03.eh_coerente(F0, FS, N, 3, 5) is True    # 36


def test_nyquist_c2_estrito():
    assert m03.abaixo_nyquist(F0, FS, N, 3, 1) is True    # 180 < 240
    assert m03.abaixo_nyquist(F0, FS, N, 4, 1) is False   # 240 == N/2
    assert m03.abaixo_nyquist(F0, FS, N, 1, 1) is True    # 60


def test_classificar_razoes_canonicas():
    assert m03.classificar_razao(F0, FS, N, 1, 1, {})[0] == "UTILIZAVEL"
    assert m03.classificar_razao(F0, FS, N, 1, 1, {})[1] == 60
    assert m03.classificar_razao(F0, FS, N, 4, 1, {})[0] == "NYQUIST_DEG"
    assert m03.classificar_razao(F0, FS, N, 12, 1, {})[0] == "NYQUIST_DEG"
    assert m03.classificar_razao(F0, FS, N, 8, 1, {})[0] == "ALIAS_DC"
    assert m03.classificar_razao(F0, FS, N, 16, 1, {})[0] == "ALIAS_DC"
    # 7/1 -> bin 420 > Nyquist -> espelho 480-420=60 -> colide com 1/1
    classe, bin_col, dono = m03.classificar_razao(F0, FS, N, 7, 1, {60: "1/1"})
    assert classe == "ALIAS"
    assert bin_col == 60
    assert dono == "1/1"
    # bin fracionário -> incoerente
    assert m03.classificar_razao(F0, FS, N, 1, 7, {})[0] == "INCOERENTE"


def test_classificacao_completa_d48():
    d = m03.classificacao_completa()
    assert d["total_h16"] == 159
    assert d["qtd_utilizaveis"] == 61
    assert d["qtd_alias"] == 16
    assert d["qtd_alias_dc"] == 2
    assert d["qtd_nyquist_degenerados"] == 2
    assert d["qtd_incoerentes"] == 78
    assert (d["qtd_utilizaveis"] + d["qtd_alias"] + d["qtd_alias_dc"]
            + d["qtd_nyquist_degenerados"] + d["qtd_incoerentes"]) == 159
    assert d["hpm12_contido_no_utilizavel"] is True


def test_alias_dc_e_nyquist_sao_os_esperados():
    d = m03.classificacao_completa()
    assert {l["razao"] for l in d["alias_dc"]} == {"8/1", "16/1"}
    assert {l["razao"] for l in d["nyquist_degenerados"]} == {"4/1", "12/1"}


def test_bins_utilizaveis_distintos_em_0_n2():
    d = m03.classificacao_completa()
    bins = [u["bin"] for u in d["utilizaveis"]]
    assert len(bins) == len(set(bins)) == 61
    assert all(0 < b < N / 2 for b in bins)
    assert bins == sorted(bins)


def test_cada_alias_colidem_com_um_utilizavel():
    d = m03.classificacao_completa()
    bins_util = {u["bin"] for u in d["utilizaveis"]}
    assert len(d["alias"]) == 16
    for l in d["alias"]:
        assert l["colisao_bin"] in bins_util
        assert l["colisao_com"] is not None


def test_varredura_m1_igual_d48_e_maximo_lcm():
    linhas = m03.varredura_paracteristica(ms=(1, 12012))
    assert linhas[0]["qtd_canais_coerentes_e_admissiveis"] == 61
    assert linhas[0]["duracao_ms"] == 10.0
    # K = 720720 (lcm 1..16): todos os 159 coerentes; restam 139 com a/b < 4
    assert linhas[1]["qtd_canais_coerentes_e_admissiveis"] == 139
    assert linhas[1]["denominadores_coerentes"] == list(range(1, 17))


def test_escalas_sem_clipping():
    assert m03.escala_sem_clipping(12) == c.D48_ESCALA_12
    assert m03.escala_sem_clipping(61) == 10.0 ** (-1.0 / 20.0) / 61


def test_nyquist_sobre_f0():
    linhas = m03.nyquist_sobre_f0()
    por_f0 = {l["f0"]: l["razoes_abais_nyquist"] for l in linhas}
    # teto a/b < 4 (f0=6000) < teto a/b < 8 (f0=3000) < teto a/b < 16 (f0=1500)
    assert por_f0[6000.0] < por_f0[3000.0] <= por_f0[1500.0]
    assert por_f0[6000.0] == 139  # a/b < 4 estrito
    assert por_f0[1500.0] == 158  # 16/1 = 16 não é < 16
