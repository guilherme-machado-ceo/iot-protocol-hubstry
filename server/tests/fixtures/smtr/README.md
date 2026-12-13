# Fixtures SMTR (NAUTAM-DT-02)

**Natureza:** observações reais com precisão geográfica reduzida.

- **Fonte:** API Centralizada de Rastreamento e Localização da Frota, da Secretaria Municipal de Transportes — SMTR, Prefeitura da Cidade do Rio de Janeiro — PCRJ (`https://its.mobilidade.rio/v1/geolocalizacao/veiculos`, beta). Ficha: https://www.data.rio/documents/bc16ed45dda5434999ed3e4e9dbee56f
- **Licença:** CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Atribuição: Secretaria Municipal de Transportes — SMTR, Prefeitura da Cidade do Rio de Janeiro — PCRJ.
- **Consulta:** `sistema=sppo`, `servico=483`, um minuto UTC por arquivo, capturado em 13/12/2026 entre 14:37 e 14:40 UTC. É uma janela independente da usada para escolher a frota do mapa `mob-483-v0` (14:25–14:35 UTC).
- **Transformação (minimização):** latitude e longitude truncadas para 3 casas decimais (erro menor que 0,001°, cerca de 111 m). Só ficam os campos lidos pelo adaptador. Nenhum outro valor foi alterado. A minimização é feita mesmo a licença permitindo redistribuição.
- **Verificação:** antes de gravar, o script confere que a regra do município (`BBOX_RIO`) classifica cada registro igual com a coordenada original e com a truncada (`_proveniencia.verificacao`). Os casos de borda, que exigem precisão total, usam vetores sintéticos nos testes unitários e são marcados como tais.
- **Reprodução:** `python3 -I capturar_fixture.py --servico 483 --minutos 1 --saida .`
