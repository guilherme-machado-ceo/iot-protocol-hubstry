#!/usr/bin/env bash
# Gera a chave de teste da execução e grava em $GITHUB_ENV (mascarada no log).
# O banco descartável recebe só prefixo, SHA-256 e validade (2 horas).
set -euo pipefail
PREFIXO=$(openssl rand -hex 4)
CHAVE="nk_${PREFIXO}_$(openssl rand -base64 32 | tr '+/' '-_' | tr -d '=\n')"
echo "::add-mask::$CHAVE"
{
  echo "CHAVE_TESTE=$CHAVE"
  echo "CHAVE_PREFIXO=$PREFIXO"
  echo "CHAVE_SHA256=$(printf %s "$CHAVE" | sha256sum | cut -d' ' -f1)"
  echo "CHAVE_EXPIRA=$(date -u -d '+2 hours' +%Y-%m-%dT%H:%M:%SZ)"
} >> "$GITHUB_ENV"
