#!/usr/bin/env bash
# Constrói o banco descartável com as migrações do commit informado (o que está na AWS).
#   montar-banco.sh <commit> <tag da imagem>
set -euo pipefail
CTX=$(mktemp -d)
git archive "$1" server/prisma/migrations | tar -x -C "$CTX" --strip-components=2
cp deploy/gcp/banco-demo/99-chave.sh "$CTX/"
docker build -q -f deploy/gcp/banco-demo/Dockerfile -t "$2" "$CTX"
