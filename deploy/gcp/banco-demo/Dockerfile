# PostgreSQL descartável da prova de portabilidade. Roda como contêiner auxiliar da
# API no Cloud Run: sem dados de produção, sem persistência, sem porta pública.
# Contexto de build: uma pasta com migrations/ (da versão implantada na AWS) e 99-chave.sh.
FROM postgres:16-alpine@sha256:e7642ac3e515e24afb33f63eb6a21f3326e4c0ae6110129f5ef206ee48502c93
COPY migrations /migrations
COPY 99-chave.sh /docker-entrypoint-initdb.d/99-chave.sh
