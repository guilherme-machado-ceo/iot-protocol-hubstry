"""M06 — Benchmark NumPy (CPU) vs CuPy (GPU NVIDIA L4).

Execução OBRIGATÓRIAMENTE remota (AWS EC2 com L4; nunca no notebook).
Este módulo define a especificação reproduzível e implementa o benchmark.

Guarda: o workload só roda quando
    NAUTAM_GPU_BENCH=1   (variável de ambiente)
E cupy importa sem erro. Caso contrário, o script imprime o plano e sai
código 3, sem executar carga pesada.

Uso remoto:
    export NAUTAM_GPU_BENCH=1
    python -m math01.src.m06_benchmark           # executa
    python -m math01.src.m06_benchmark --dry-run # só imprime o plano

Documentação completa: math01/ESPECIFICACAO_BENCHMARK_GPU.md
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from . import constants as c

N_RESULTADOS = Path(__file__).resolve().parents[1] / "results"

# ---------------------------------------------------------------------------
# Parâmetros reproduzíveis (fixos; não ajustar para "melhorar" o resultado)
# ---------------------------------------------------------------------------
SEMENTE = 20261213
NS = (480, 4800, 48000, 480000, 4_800_000)
NS_OPCIONAL = (48_000_000,)  # só com --tudo (memória/tempo maiores)
KS = (12, 61, 241)
AQUECIMENTO = 5
REPETICOES = 11
TOLERANCIA_REL = 5e-3  # float32 vs referência float64 (CPU)
LIMITE_POR_REPETICAO_S = 300.0
LIMITE_TOTAL_MIN = 60.0
OOM_CONSECUTIVOS_PARA_PARAR = 3
BLOCO_GERACAO = 250_000  # amostras por bloco na geração de dados

OPERACOES = ("synth", "pcm", "rfft", "goertzel", "pipeline")


# ---------------------------------------------------------------------------
# Guardas
# ---------------------------------------------------------------------------

def gpu_disponivel() -> bool:
    """Só executa com NAUTAM_GPU_BENCH=1 e cupy importável."""
    if os.environ.get("NAUTAM_GPU_BENCH") != "1":
        return False
    try:
        import cupy  # noqa: F401
        return True
    except Exception:
        return False


def nvidia_smi_query(*args: str) -> str:
    try:
        return subprocess.run(
            ["nvidia-smi", *args], capture_output=True, text=True, timeout=30
        ).stdout.strip()
    except Exception:
        return "indisponivel"


def e_gpu(xp) -> bool:
    return hasattr(xp, "cuda")


# ---------------------------------------------------------------------------
# Geração de dados (uma vez por N, K; semente fixa por par)
# ---------------------------------------------------------------------------

def gerar_dados(n: int, k: int) -> dict:
    """K tons coerentes distintos + ruído AWGN (20 dB). Determinístico."""
    rng = np.random.default_rng(SEMENTE)
    bins = np.unique(np.linspace(2, n // 2 - 1, k).astype(np.int64))
    i = np.arange(len(bins))
    amps = 0.1 + 0.9 * rng.random(len(bins))
    fases = -math.pi * i * (i + 1) / len(bins)
    s = np.zeros(n)
    for lo in range(0, n, BLOCO_GERACAO):
        hi = min(n, lo + BLOCO_GERACAO)
        idx = np.arange(lo, hi)[:, None] * bins[None, :] / n
        s[lo:hi] = np.sum(amps[None, :] * np.sin(2.0 * math.pi * idx + fases[None, :]), axis=1)
    escala = 10.0 ** (-1.0 / 20.0) / len(bins)
    pcm = np.clip(np.rint(s * escala * c.D48_PCM_MAX), -c.D48_PCM_MAX, c.D48_PCM_MAX)
    ps = float(np.mean((pcm / c.D48_PCM_MAX) ** 2))
    sigma = math.sqrt(ps / 10.0 ** (20.0 / 10.0))
    y = pcm / c.D48_PCM_MAX + sigma * rng.standard_normal(n)
    return {
        "n": n,
        "bins": bins,
        "amps": amps,
        "fases": fases,
        "s": s.astype(np.float32),
        "pcm": pcm.astype(np.float32),
        "y": y.astype(np.float32),
        "escala": float(escala),
    }


def para_backend(d: dict, xp) -> dict:
    """Copia os dados para o backend (np ou cupy)."""
    return {
        "n": d["n"],
        "bins": d["bins"],
        "amps": d["amps"],
        "fases": d["fases"],
        "s": xp.array(d["s"], dtype=xp.float32),
        "pcm": xp.array(d["pcm"], dtype=xp.float32),
        "y": xp.array(d["y"], dtype=xp.float32),
        "escala": xp.array(d["escala"], dtype=xp.float32),
    }


def para_ref64(d: dict) -> dict:
    """Oracle float64 (mesma função, precisão dupla, CPU)."""
    n = d["n"]
    return {
        "n": n,
        "bins": d["bins"],
        "amps": d["amps"].astype(np.float64),
        "fases": d["fases"].astype(np.float64),
        "s": d["s"].astype(np.float64),
        "pcm": d["pcm"].astype(np.float64),
        "y": d["y"].astype(np.float64),
        "escala": np.float64(d["escala"]),
        "idx": {np.float64: np.arange(n, dtype=np.float64)},
    }


# ---------------------------------------------------------------------------
# Operações (mesma implementação para np e cupy; o backend entra como xp)
# ---------------------------------------------------------------------------
#
# "goertzel" aqui é a forma paralela da mesma grandeza: a magnitude do bin
# k da DFT, |X[k]| = |sum y[n] e^{-2pi i k n / N}|, computada por produto
# interno complexo vetorial (um kernel por bin). A recorrência escalar de
# Goertzel (M05) calcula a mesma quantidade em O(N) serial; a forma
# paralela mantém o custo O(KN) e usa a GPU.

def op_synth(d: dict, xp, dtype) -> "ndarray":
    n = d["n"]
    idx = d["idx"][dtype]
    out = xp.zeros(n, dtype=dtype)
    for b, a, f in zip(d["bins"], d["amps"], d["fases"]):
        out = out + a * xp.sin(2.0 * math.pi * b * idx / n + f)
    return out


def op_pcm(d: dict, xp, dtype) -> "ndarray":
    y = d["y"].astype(dtype)
    q = xp.rint(y * c.D48_PCM_MAX)
    return xp.clip(q, -c.D48_PCM_MAX, c.D48_PCM_MAX)


def op_rfft(d: dict, xp, dtype) -> "ndarray":
    return xp.abs(xp.fft.rfft(d["y"].astype(dtype)))


def op_goertzel(d: dict, xp, dtype) -> "ndarray":
    n = d["n"]
    y = d["y"].astype(dtype)
    idx = d["idx"][dtype]
    out = xp.empty(len(d["bins"]), dtype=dtype)
    for j in range(len(d["bins"])):
        e = xp.exp(-2j * xp.pi * float(d["bins"][j]) * idx / n)
        out[j] = xp.abs(xp.vdot(e, y))
    return out


def op_pipeline(d: dict, xp, dtype) -> "ndarray":
    n = d["n"]
    idx = d["idx"][dtype]
    s = xp.zeros(n, dtype=dtype)
    for b, a, f in zip(d["bins"], d["amps"], d["fases"]):
        s = s + a * xp.sin(2.0 * math.pi * b * idx / n + f)
    q = xp.clip(xp.rint(s * d["escala"] * c.D48_PCM_MAX), -c.D48_PCM_MAX, c.D48_PCM_MAX)
    y = q.astype(dtype) / c.D48_PCM_MAX
    out = xp.empty(len(d["bins"]), dtype=dtype)
    for j in range(len(d["bins"])):
        e = xp.exp(-2j * xp.pi * float(d["bins"][j]) * idx / n)
        out[j] = xp.abs(xp.vdot(e, y))
    return out


OPERACOES_FN = {
    "synth": op_synth,
    "pcm": op_pcm,
    "rfft": op_rfft,
    "goertzel": op_goertzel,
    "pipeline": op_pipeline,
}

# ---------------------------------------------------------------------------
# Cronometragem e tolerância
# ---------------------------------------------------------------------------

def cronometrar(fn, args, xp, aquec: int, reps: int) -> list[float]:
    for _ in range(aquec):
        fn(*args)
    if e_gpu(xp):
        xp.cuda.Stream.null.synchronize()
    ts = []
    for _ in range(reps):
        if e_gpu(xp):
            s = xp.cuda.Event(enable_timing=True)
            t = xp.cuda.Event(enable_timing=True)
            s.record()
            fn(*args)
            t.record()
            t.synchronize()
            ts.append(s.elapsed_time(t) / 1000.0)
        else:
            t0 = time.perf_counter()
            fn(*args)
            ts.append(time.perf_counter() - t0)
    return ts


def estatisticas(ts: list[float]) -> dict:
    a = np.asarray(ts, dtype=np.float64)
    return {
        "mediana_s": float(np.median(a)),
        "media_s": float(np.mean(a)),
        "p95_s": float(np.percentile(a, 95)),
        "min_s": float(np.min(a)),
        "cv": float(np.std(a) / np.mean(a)) if np.mean(a) > 0 else None,
    }


def tolerancia_ok(resultado, ref, tol: float) -> tuple[bool | None, float | None]:
    r = np.asarray(resultado, dtype=np.float64).ravel()
    f = np.asarray(ref, dtype=np.float64).ravel()
    if r.shape != f.shape:
        return False, None
    maxabs = float(np.max(np.abs(r - f))) if r.size else 0.0
    escala = float(np.max(np.abs(f))) if f.size else 1.0
    return (maxabs <= tol * max(escala, 1e-30)), maxabs


# ---------------------------------------------------------------------------
# Execução
# ---------------------------------------------------------------------------

def executar(ns: tuple[int, ...]) -> int:
    if not gpu_disponivel():
        print("M06: execução remota obrigatória (NAUTAM_GPU_BENCH=1 + cupy importável).")
        print("Plano:", ", ".join(f"N={n}" for n in ns), "x K =", ", ".join(map(str, KS)))
        print("Ver math01/ESPECIFICACAO_BENCHMARK_GPU.md para o procedimento completo.")
        return 3

    import cupy as xp

    N_RESULTADOS.mkdir(parents=True, exist_ok=True)
    t_inicio = time.time()
    linhas: list[dict] = []
    oom_consecutivos = 0
    manifest = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "cupy": xp.__version__,
        "driver": nvidia_smi_query("--query-gpu=driver_version", "--format=csv,noheader"),
        "gpu": nvidia_smi_query("--query-gpu=name,memory.total,clocks.max.sm", "--format=csv,noheader"),
        "seed": SEMENTE,
        "aquecimento": AQUECIMENTO,
        "repeticoes": REPETICOES,
        "tolerancia_rel": TOLERANCIA_REL,
        "ns": list(ns),
        "ks": list(KS),
    }

    for n in ns:
        if (time.time() - t_inicio) / 60.0 > LIMITE_TOTAL_MIN:
            manifest["interrompido"] = f"limite total de {LIMITE_TOTAL_MIN} min atingido"
            break
        for k in KS:
            if (time.time() - t_inicio) / 60.0 > LIMITE_TOTAL_MIN:
                break
            try:
                d_base = gerar_dados(n, k)
            except Exception as e:
                manifest.setdefault("falhas_geracao", []).append(f"N={n} K={k}: {e}")
                continue
            d64 = para_ref64(d_base)
            d_np = para_backend(d_base, np)
            d_np["idx"] = {np.float32: np.arange(n, dtype=np.float32),
                           np.float64: np.arange(n, dtype=np.float64)}
            d_cp = para_backend(d_base, xp)
            d_cp["idx"] = {np.float32: xp.arange(n, dtype=xp.float32),
                           np.float64: xp.arange(n, dtype=xp.float64)}

            # Oracle float64 em CPU (mesmas funções, precisão dupla)
            ref_goertzel = OPERACOES_FN["goertzel"](d64, np, np.float64)
            ref_rfft = OPERACOES_FN["rfft"](d64, np, np.float64)
            ref_pipeline = OPERACOES_FN["pipeline"](d64, np, np.float64)
            ref_synth = d64["s"]
            ref_pcm = d64["pcm"]

            for nome_backend, xp_b, d_b, dtypes in (
                ("numpy_cpu", np, d_np, (np.float32, np.float64)),
                ("cupy_gpu", xp, d_cp, (np.float32,)),
            ):
                for op in OPERACOES:
                    fn = OPERACOES_FN[op]
                    for dtype in dtypes:
                        rota = "gpu" if e_gpu(xp_b) else "cpu"
                        try:
                            ts = cronometrar(fn, (d_b, xp_b, dtype), xp_b, AQUECIMENTO, REPETICOES)
                            est = estatisticas(ts)
                            if max(ts) > LIMITE_POR_REPETICAO_S:
                                est["timeout_markado"] = True
                        except MemoryError:
                            if rota == "gpu":
                                oom_consecutivos += 1
                            linhas.append({"op": op, "N": n, "K": k, "backend": nome_backend,
                                           "dtype": dtype.__name__, "erro": "OOM"})
                            if rota == "gpu" and oom_consecutivos >= OOM_CONSECUTIVOS_PARA_PARAR:
                                manifest["interrompido"] = f"{OOM_CONSECUTIVOS_PARA_PARAR} OOM consecutivos"
                            continue
                        except Exception as e:
                            linhas.append({"op": op, "N": n, "K": k, "backend": nome_backend,
                                           "dtype": dtype.__name__, "erro": str(e)})
                            continue
                        oom_consecutivos = 0
                        tol_ok, maxabs = (None, None)
                        try:
                            out = fn(d_b, xp_b, dtype)
                            ref = {"goertzel": ref_goertzel, "rfft": ref_rfft,
                                   "pipeline": ref_pipeline, "synth": ref_synth,
                                   "pcm": ref_pcm}[op]
                            out_np = out.get() if e_gpu(xp_b) else out
                            if op == "rfft":
                                tol_ok, maxabs = tolerancia_ok(out_np, ref[: len(out_np)], TOLERANCIA_REL)
                            else:
                                tol_ok, maxabs = tolerancia_ok(out_np, ref, TOLERANCIA_REL)
                        except Exception:
                            pass
                        linha = {"op": op, "N": n, "K": k, "backend": nome_backend,
                                 "dtype": dtype.__name__}
                        linha.update(est)
                        linha["tolerancia_ok"] = tol_ok
                        linha["max_abs_diff"] = maxabs
                        linhas.append(linha)
                if "interrompido" in manifest:
                    break
        if "interrompido" in manifest:
            break

    destino = N_RESULTADOS / "m06_benchmark.csv"
    colunas = ["op", "N", "K", "backend", "dtype", "mediana_s", "media_s", "p95_s",
               "min_s", "cv", "timeout_markado", "tolerancia_ok", "max_abs_diff", "erro"]
    with destino.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=colunas, extrasaction="ignore")
        w.writeheader()
        for l in linhas:
            w.writerow(l)
    (N_RESULTADOS / "m06_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"M06: {len(linhas)} linhas em {destino}")
    print(f"M06: manifest em {N_RESULTADOS / 'm06_manifest.json'}")
    if "interrompido" in manifest:
        print("M06: INTERROMPIDO:", manifest["interrompido"])
        return 4
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Benchmark NumPy/CuPy L4 (execução remota)")
    p.add_argument("--dry-run", action="store_true", help="imprime o plano sem executar")
    p.add_argument("--tudo", action="store_true", help="inclui o volume máximo (48M amostras)")
    args = p.parse_args()
    ns = NS + (NS_OPCIONAL if args.tudo else ())
    if args.dry_run:
        print("Plano do benchmark M06 (dry-run local, sem GPU):")
        for n in ns:
            for k in KS:
                for op in OPERACOES:
                    print(f"  N={n:>9d} K={k:<4d} {op:<10s} [cpu f32/f64 + gpu f32]")
        print(f"semente={SEMENTE}, aquecimento={AQUECIMENTO}, repeticoes={REPETICOES}, "
              f"tolerancia_rel={TOLERANCIA_REL}, limite_total={LIMITE_TOTAL_MIN} min")
        return 0
    return executar(ns)


if __name__ == "__main__":
    sys.exit(main())
