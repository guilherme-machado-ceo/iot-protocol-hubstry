# PostgreSQL descartável da prova de portabilidade. Roda como contêiner auxiliar da
# API no Cloud Run: sem dados de produção, sem persistência, sem porta pública.
# Contexto de build: uma pasta com migrations/ (da versão implantada na AWS) e 99-chave.sh.
FROM postgres:16-alpine
COPY migrations /migrations
COPY 99-chave.sh /docker-entrypoint-initdb.d/99-chave.sh
