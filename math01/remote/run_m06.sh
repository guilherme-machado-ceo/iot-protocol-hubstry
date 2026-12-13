#!/usr/bin/env bash
# Runbook M06 — benchmark NumPy/CuPy em GPU L4 (NAUTAM-MATH-01)
#
# Uso: EXECUTAR NA INSTÂNCIA REMOTA (não no notebook).
# Pré-requisitos: git clone do repositório na branch research/nautam-math01,
# venv com numpy + cupy-cuda12x, nvidia-smi funcional.
#
# Especificação completa: math01/ESPECIFICACAO_BENCHMARK_GPU.md

set -euo pipefail

# 0) Verificações de ambiente ---------------------------------------------
command -v nvidia-smi >/dev/null || { echo "FALHA: nvidia-smi ausente"; exit 2; }
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader

command -v git >/dev/null || { echo "FALHA: git ausente"; exit 2; }
git rev-parse --abbrev-ref HEAD | grep -q 'research/nautam-math01' \
  || { echo "FALHA: branch errada (esperado research/nautam-math01)"; exit 2; }

python3 -m venv .venv 2>/dev/null || true
# shellcheck disable=SC1091
source .venv/bin/activate
pip install --quiet numpy cupy-cuda12x

# 1) Dry-run (plano, sem carga) --------------------------------------------
NAUTAM_GPU_BENCH=1 python -m math01.src.m06_benchmark --dry-run

# 2) Run completo (20-40 min esperados; limite interno: 60 min) -------------
NAUTAM_GPU_BENCH=1 python -m math01.src.m06_benchmark

# 3) Artefatos ---------------------------------------------------------------
echo
echo "=== artefatos ==="
ls -la math01/results/m06_benchmark.csv math01/results/m06_manifest.json
echo
echo "=== manifest ==="
cat math01/results/m06_manifest.json
echo
echo "=== primeira pagina do CSV ==="
head -20 math01/results/m06_benchmark.csv

echo
echo "Proximo passo (DO CLOUDSHELL/NOTEBOOK): trazer os 2 artefatos para o"
echo "repositorio e ENCERRAR a instancia:"
echo "  aws ec2 terminate-instances --instance-ids <id> --region <regiao>"
