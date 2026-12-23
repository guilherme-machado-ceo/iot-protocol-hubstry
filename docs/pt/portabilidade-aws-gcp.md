<!-- markdownlint-disable MD013 -->

# Prova de portabilidade do Nautam: AWS e Google Cloud

**Situação:** prova concluída em 23/12/2026, com 13 de 13 testes equivalentes ([execução 51383442882](https://github.com/guilherme-machado-ceo/iot-protocol-hubstry/actions/runs/51383442882)).

A prova executa, no Google Cloud, a mesma imagem de contêiner que atende a produção do Nautam na AWS (Amazon Web Services). A imagem é copiada, não reconstruída. Ela segue o padrão OCI (Open Container Initiative, iniciativa de contêineres abertos), aceito pelas duas nuvens.

## O que a prova demonstra

| Pergunta | Evidência |
| --- | --- |
| É a mesma imagem? | O digest, impressão digital criptográfica da imagem, é lido na tarefa em execução na AWS e conferido com o que o Cloud Run informa sobre a revisão. O valor apenas pedido na configuração não é aceito como evidência. |
| Ela se comporta igual? | Seis testes públicos comparam a AWS com o Google Cloud. Sete testes com chave comparam o Google Cloud com a mesma imagem executada no GitHub Actions. |
| Qual é o tempo de resposta? | Medições alternadas nas duas nuvens, ambas em São Paulo, a partir da mesma máquina. |
| A produção foi preservada? | O workflow usa um papel da AWS só de leitura, e a versão em execução é conferida antes e depois. |

## Resultados

### Identidade da imagem

| Item | Valor |
| --- | --- |
| Commit de origem | `8723f42ea18bb75a58d7421c820bbcb0b6e10405` |
| Digest em execução na AWS | `sha256:4160db9ab612e42a7bdedaf39c65b0dcade0fa5ebd02d5168b2559d76a3b64a6` |
| Digest da cópia no Google Cloud | `sha256:4160db9ab612e42a7bdedaf39c65b0dcade0fa5ebd02d5168b2559d76a3b64a6` |
| Digest informado pelo Cloud Run | `sha256:8d6ff8d088ed52a4a64014f9ba66714e94c21248fcbdb50cb4124786f0dd6c08` |
| Plataforma | `linux/amd64` |

Os dois primeiros valores são idênticos. O terceiro é diferente porque as nuvens informam níveis distintos da mesma imagem. A AWS informa o índice, que lista os conteúdos por plataforma. O Cloud Run informa o item `linux/amd64` desse índice. O workflow lê o índice da AWS e confere que o item está nele.

### Comportamento

| Grupo | Comparação | Resultado |
| --- | --- | --- |
| Rotas públicas, contrato da API, painel e recusas | AWS e Google Cloud | 6 de 6 iguais |
| Cálculo, validação e gravação no banco, com chave | Google Cloud e a mesma imagem no GitHub Actions | 7 de 7 iguais |

### Tempo de resposta

Foram 60 requisições por rota em cada nuvem, sem falhas. Os tempos incluem a rede entre a máquina do GitHub e São Paulo.

| Rota | Nuvem | Mediana (ms) | Percentil 95 (ms) |
| --- | --- | --- | --- |
| `/live`, página sem banco | AWS | 122,8 | 123,1 |
| `/live`, página sem banco | Google Cloud | 158,1 | 160,5 |
| `/api/health`, consulta mínima ao banco | AWS | 123,7 | 124,3 |
| `/api/health`, consulta mínima ao banco | Google Cloud | 128,1 | 140,7 |

O percentil 95 é o tempo que 95% das respostas não ultrapassaram. A partida a frio, primeira resposta após o serviço chegar a zero instância, não foi medida.

## Como funciona

A API depende de um banco PostgreSQL, que na AWS é privado. No Cloud Run, ela recebe um banco descartável, com a mesma estrutura e sem dados de produção. O serviço é privado e varia de zero a uma instância.

## Limites declarados

- As rotas com chave não são testadas na produção da AWS, porque isso exigiria criar uma chave no banco real.
- A API usa 0,25 vCPU (processador virtual) na AWS e 1 vCPU no Cloud Run. O tempo de resposta não isola o efeito da nuvem.
- O banco é gerenciado na AWS e descartável no Google Cloud. A prova trata da aplicação, não da migração de dados, da troca automática em caso de falha nem da alta disponibilidade entre nuvens.
- A amostra é curta e não sustenta alegação de disponibilidade contratual.
- O Nautam Live, com sua coleta periódica, continua só na AWS.

## Custo

| Item | Estimativa |
| --- | --- |
| AWS, produção atual | Cerca de US$ 55 por mês, com banco gerenciado e balanceador (estimativa de `criar-infra-nautam.sh`); a prova não a altera. |
| Google Cloud, Cloud Run | Sem cobrança por instância parada; o uso da prova fica dentro da cota gratuita, se ela não for consumida por outros serviços. |
| Google Cloud, imagens | Na ordem de centavos por mês. Versões com mais de 7 dias são apagadas, exceto as 3 mais novas de cada imagem. |

Os dois valores não são equivalentes: a produção na AWS fica sempre ligada e inclui banco persistente.

## Execução

1. Autorização única: `deploy/gcp/preparar-portabilidade.sh`, uma vez no AWS CloudShell e uma vez no Google Cloud Shell. O arquivo reconhece onde está.
2. Disparo do workflow **Portabilidade AWS-GCP** na `main`, com aprovação do ambiente `production`.
3. O relatório sai no resumo da execução e como artefato.
