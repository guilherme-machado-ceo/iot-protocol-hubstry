#!/usr/bin/env bash
# Prepara o ambiente local: núcleo Python, API e demo web.
# Uso: scripts/setup.sh
set -euo pipefail
cd "$(dirname "$0")/.."

for f in git python3 node npm; do
  command -v "$f" >/dev/null || { echo "Falta instalar: $f" >&2; exit 1; }
done

python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt -c constraints-dashboard.txt
(cd server && npm ci && npx prisma generate)
(cd demo-web/harmonic-demo && npm ci)

.venv/bin/python -m unittest discover -s tests/python
echo "Ambiente pronto. Ative o Python com: source .venv/bin/activate"
