"""Testes M04 — endereçamento, multiplexação, colisões e sincronização."""
from __future__ import annotations

import math
from math import comb

from math01.src import m04_escalabilidade as m04
from math01.src import constants as c


def test_capacidade_enderecagem():
    res = m04.capacidade_enderecagem(12)
    assert res["identidades_por_f0"] == 318
    assert res["bandas_necessarias_12_canais"] == 1
    assert m04.capacidade_enderecagem(100)["bandas_necessarias_12_canais"] == 9
    assert m04.capacidade_enderecagem(100000)["bandas_necessarias_318"] == 315


def test_colisao_hash_aniversario():
    p159 = m04.colisao_hash_enderecos(159, 48)
    assert abs(p159 - comb(159, 2) / 2**48) < 1e-20
    assert p159 < 1e-10
    assert m04.colisao_hash_enderecos(318, 48) > p159


def test_multiplexacao_12_canais_um_slot():
    r = m04.modelo_multiplexacao(12, 61, c.D48_DURACAO)
    assert r["slots_t"] == 1
    assert r["superquadro_ms"] == 10.0
    assert r["capacidade"] == 61
    assert r["lugar_ocioso"] == 49
    assert r["refresh_por_dispositivo_hz"] == 100.0
    assert r["throughput_total_valores_por_s"] == 6100.0


def test_refresh_igual_inverso_do_superquadro():
    for m in (100, 1000, 10000, 100000):
        r = m04.modelo_multiplexacao(m, 61, c.D48_DURACAO)
        superquadro_s = r["slots_t"] * c.D48_DURACAO
        assert math.isclose(r["refresh_por_dispositivo_hz"], 1.0 / superquadro_s, rel_tol=1e-12)
        assert r["capacidade"] >= m
        assert r["capacidade"] - m < 61  # menos de um slot de folga


def test_100000_dispositivos_1640_slots():
    r = m04.modelo_multiplexacao(100000, 61, c.D48_DURACAO)
    assert r["slots_t"] == 1640
    assert r["superquadro_ms"] == 16400.0
    assert math.isclose(r["refresh_por_dispositivo_hz"], 1.0 / 16.4, rel_tol=1e-12)


def test_quadratura_dobra_a_capacidade_por_slot():
    base = m04.modelo_multiplexacao(100, 61, c.D48_DURACAO)
    iq = m04.modelo_multiplexacao(100, 61, c.D48_DURACAO, iq=True)
    assert iq["slots_t"] == 1
    assert iq["capacidade"] == 122
    assert iq["throughput_total_valores_por_s"] == 2 * base["throughput_total_valores_por_s"]


def test_sincronizacao_cfo():
    res = m04.analise_sincronizacao()
    assert res["periodo_de_ressincronizacao_d48_s"] == 0.01
    # sinc(x) = 0.5 -> x* ~ 0,6033545 bin
    assert abs(res["tolerancia_cfo_bin"] - 0.6033545644016143) < 1e-9
    # ~60,3 Hz em D48 (100 Hz por bin)
    assert abs(res["tolerancia_cfo_hz"] - 60.33545644016143) < 1e-6


def test_colissoes_estruturais():
    res = m04.analise_colissoes()
    assert res["tabela_hpm12"]["menor_separacao_bins"] == 4
    assert res["conjunto_utilizavel_61"]["pares_com_separacao_1_bin"] == 10
    assert res["alias"]["canais_colidentes"] == 16
    assert res["alias"]["colapsados_em_dc"] == 2
    assert res["alias"]["nyquist_degenerados"] == 2
    assert res["alias"]["incoerentes_vazamento"] == 78
    assert res["hash_enderecos"]["p_colisao_159_enderecos_48bits"] < 1e-10


def test_relatorio_m04_coerente_com_json():
    import json
    from pathlib import Path

    rep = m04.relatorio()
    assert rep["constantes"]["canais_utilizaveis_d48"] == 61
    assert len(rep["populacoes"]) == 5
    por_m = {p["fdm_apenas"]["populacao"]: p["fdm_apenas"] for p in rep["populacoes"]}
    assert por_m[12]["refresh_por_dispositivo_hz"] == 100.0
    assert por_m[100000]["slots_t"] == 1640
    caminho = Path(__file__).resolve().parents[1] / "results" / "m04_escalabilidade.json"
    if caminho.exists():
        salvo = json.loads(caminho.read_text(encoding="utf-8"))
        assert salvo["constantes"]["canais_utilizaveis_d48"] == 61
