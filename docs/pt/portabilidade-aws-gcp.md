<!-- markdownlint-disable MD013 -->

# Prova de portabilidade do Nautam: AWS e Google Cloud

**Situação:** implementação pronta; resultados ainda não medidos.

A prova executa, no Google Cloud, a mesma imagem de contêiner que atende a produção do Nautam na AWS (Amazon Web Services). A imagem é copiada, não reconstruída. Ela segue o padrão OCI (Open Container Initiative, iniciativa de contêineres abertos), aceito pelas duas nuvens.

## O que a prova demonstra

| Pergunta | Evidência |
| --- | --- |
| É a mesma imagem? | O digest, impressão digital criptográfica da imagem, é lido na tarefa em execução na AWS e conferido com o que o Cloud Run informa sobre a revisão. O valor apenas pedido na configuração não é aceito como evidência. |
| Ela se comporta igual? | Seis testes públicos comparam a AWS com o Google Cloud. Sete testes com chave comparam o Google Cloud com a mesma imagem executada no GitHub Actions. |
| Qual é o tempo de resposta? | Medições alternadas nas duas nuvens, ambas em São Paulo, a partir da mesma máquina. |
| A produção foi preservada? | O workflow usa um papel da AWS só de leitura, e a versão em execução é conferida antes e depois. |

## Como funciona

A API depende de um banco PostgreSQL, que na AWS é privado. No Cloud Run, ela recebe um banco descartável, com a mesma estrutura e sem dados de produção. O serviço é privado e varia de zero a uma instância.

## Limites declarados

- As rotas com chave não são testadas na produção da AWS, porque isso exigiria criar uma chave no banco real.
- A API usa 0,25 vCPU (processador virtual) na AWS e 1 vCPU no Cloud Run. O tempo de resposta não isola o efeito da nuvem.
- O banco é gerenciado na AWS e descartável no Google Cloud. A prova trata da aplicação, não da migração de dados.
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
