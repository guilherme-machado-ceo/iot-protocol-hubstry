"""Testes M06 — guarda remota, geração determinística e consistência das ops (CPU)."""
from __future__ import annotations

import numpy as np
import pytest

from math01.src import m06_benchmark as m06


def _dados_com_idx(n: int, k: int) -> dict:
    d = m06.gerar_dados(n, k)
    d["idx"] = {np.float32: np.arange(n, dtype=np.float32),
                np.float64: np.arange(n, dtype=np.float64)}
    return d


def test_guarda_sem_ambiente(monkeypatch):
    monkeypatch.delenv("NAUTAM_GPU_BENCH", raising=False)
    assert m06.gpu_disponivel() is False
    assert m06.executar((480,)) == 3


def test_guarda_com_ambiente_sem_cupy(monkeypatch):
    monkeypatch.setenv("NAUTAM_GPU_BENCH", "1")
    try:
        import cupy  # noqa: F401
        pytest.skip("cupy instalado; a asserção não vale neste ambiente")
    except ImportError:
        assert m06.gpu_disponivel() is False


def test_gerar_dados_deterministico():
    a = m06.gerar_dados(480, 12)
    b = m06.gerar_dados(480, 12)
    assert np.array_equal(a["y"], b["y"])
    assert np.array_equal(a["bins"], b["bins"])
    assert np.array_equal(a["amps"], b["amps"])


def test_gerar_dados_bins_validos():
    d = m06.gerar_dados(4800, 61)
    assert d["n"] == 4800
    assert len(d["bins"]) == 61
    assert len(set(int(b) for b in d["bins"])) == 61
    assert int(d["bins"].min()) >= 2
    assert int(d["bins"].max()) < d["n"] // 2
    assert np.all(np.isfinite(d["y"]))
    # ruído de 20 dB: y = pcm/32767 + sigma·ruído tem dispersão maior que o pcm
    assert d["y"].std() > (d["pcm"] / 32767.0).std()


def test_synth_reproduce_o_sinal():
    d = _dados_com_idx(480, 12)
    s64 = m06.op_synth(d, np, np.float64)
    assert s64.shape == (480,)
    assert np.max(np.abs(s64 - d["s"].astype(np.float64))) < 1e-6


def test_pcm_igual_a_formula():
    d = _dados_com_idx(480, 12)
    y = d["y"].astype(np.float64)
    esperado = np.clip(np.rint(y * 32767), -32767, 32767)
    assert np.array_equal(m06.op_pcm(d, np, np.float64), esperado)


def test_goertzel_igual_a_rfft_nos_bins():
    d = _dados_com_idx(4800, 61)
    out = m06.op_goertzel(d, np, np.float64)
    mags = np.abs(np.fft.rfft(d["y"].astype(np.float64)))
    escala = float(mags.max())
    for j, b in enumerate(d["bins"]):
        assert abs(out[j] - mags[int(b)]) < 1e-8 * escala


def test_rfft_formato():
    d = _dados_com_idx(480, 12)
    out = m06.op_rfft(d, np, np.float64)
    assert out.shape == (480 // 2 + 1,)
    assert np.all(np.isfinite(out))


def test_pipeline_igual_goertzel_do_proprio_fluxo():
    d = _dados_com_idx(480, 12)
    d64 = m06.para_ref64(d)
    out = m06.op_pipeline(d64, np, np.float64)
    s = m06.op_synth(d64, np, np.float64)
    q = np.clip(np.rint(s * float(d64["escala"]) * 32767), -32767, 32767)
    mags = np.abs(np.fft.rfft(q / 32767.0))
    escala = float(mags.max())
    for j, b in enumerate(d["bins"]):
        assert abs(out[j] - mags[int(b)]) < 1e-8 * escala


def test_tolerancia_ok():
    ok, diff = m06.tolerancia_ok(np.array([1.0, 2.0]), np.array([1.0, 2.0 + 1e-4]), 1e-3)
    assert ok is True
    assert diff == pytest.approx(1e-4, rel=1e-9)
    ok2, _ = m06.tolerancia_ok(np.array([1.0]), np.array([1.1]), 1e-3)
    assert ok2 is False
    ok3, diff3 = m06.tolerancia_ok(np.array([1.0]), np.array([1.0, 2.0]), 1e-3)
    assert ok3 is False
    assert diff3 is None


def test_estatisticas():
    est = m06.estatisticas([1.0, 2.0, 3.0, 4.0, 100.0])
    assert est["mediana_s"] == 3.0
    assert est["min_s"] == 1.0
    assert est["media_s"] == pytest.approx(22.0)
    assert est["p95_s"] >= est["mediana_s"]
    assert est["cv"] > 1.0  # outlier 100 desvia


def test_main_dry_run_retorna_zero(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["m06", "--dry-run"])
    assert m06.main() == 0
    saida = capsys.readouterr().out
    assert "N=      480 K=12" in saida
    assert "N=  4800000 K=241" in saida
    assert "semente=20261213" in saida


def test_main_dry_run_tudo_inclui_volume_maximo(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["m06", "--dry-run", "--tudo"])
    assert m06.main() == 0
    assert "N= 48000000 K=241" in capsys.readouterr().out
