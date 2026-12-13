# NAUTAM-DT-04C — Smart Climate: reteste em GitHub Codespaces

## 1. Resultado executivo

Nenhuma fonte passou na qualificação. M03 não foi iniciado.

- **B1 resolvido:** o bloqueio de rede do sandbox do Kiro não se repete no
  GitHub Codespaces. As origens do CEMADEN e do INMET responderam.
- **CEMADEN:** `HOLD` técnico e `HOLD` jurídico. A API existe e tem contrato
  publicado, mas toda rota exige token emitido mediante credenciais de usuário.
- **INMET:** `HOLD` técnico e `HOLD` jurídico. O inventário de estações é
  aberto, mas as observações não foram entregues sem token.
- **Nenhuma licença de dados localizada** para as duas fontes. Nenhuma
  proibição expressa foi localizada.

Este documento complementa, sem alterar,
`docs/pt/nautam-live-clima.md` e `docs/pt/nautam-live-clima-fontes.md`.

## 2. Base, escopo e método

- **Base:** `main@1fd8bd2`, merge da PR #72.
- **Ambiente:** GitHub Codespaces. Nenhuma execução local, na AWS ou no GCP.
- **Data das consultas:** 13/12/2026, entre 17:24:27 e 17:27:11 UTC
  (Coordinated Universal Time, tempo universal coordenado).
- **Ordem:** CEMADEN, depois INMET.
- **Endpoints de partida:** seção 9 de `docs/pt/nautam-live-clima-fontes.md`.
- **Minimização:** cada requisição pediu os bytes 0 a 65535
  (`Range: bytes=0-65535`), com tempo limite de 25 s e até 5
  redirecionamentos.
- **Sem contorno:** nenhuma tentativa de contornar CAPTCHA, proteção
  anti-robô, autenticação ou token. Nenhuma credencial foi solicitada,
  criada ou usada.

### 2.1. HTTP 200 e HTTP 206

O código registrado é o código final devolvido pela origem, sem
interpretação:

- **HTTP 206 (Partial Content, conteúdo parcial):** a origem atendeu o
  pedido de faixa e devolveu só parte do recurso. É resposta de sucesso. O
  tamanho registrado é o da parte recebida, não o do recurso.
- **HTTP 200 (OK):** a origem ignorou o pedido de faixa e devolveu o recurso
  inteiro, ou um recurso sem suporte a faixas.

Por isso, o inventário do INMET aparece com 200 e 264.503 bytes: o servidor
não respeitou a faixa pedida.

## 3. Matriz de evidências HTTP

Formato de cada linha: instante UTC, código HTTP final, latência total, tipo
de conteúdo, redirecionamentos e bytes recebidos.

### 3.1. CEMADEN

Centro Nacional de Monitoramento e Alertas de Desastres Naturais (CEMADEN).

```text
17:24:27  206  1,05 s  text/html                  2 redir.   5.349 B
  https://sws.cemaden.gov.br/
  -> /PED/api/ui -> https://sws.cemaden.gov.br/PED/api/ui/
17:24:28  200  2,08 s  text/html; charset=UTF-8   1 redir.  70.740 B
  https://www2.cemaden.gov.br/pluviometros-automatico/
  -> http://www2.cemaden.gov.br/pluviometros-automatico/
17:24:30  404  1,09 s  application/json           1 redir.      26 B
  https://www.cemaden.gov.br/mapainterativo/
  -> https://www.gov.br/cemaden/mapainterativo/
17:24:31  206  0,70 s  text/html                  0 redir.  35.309 B
  https://mapainterativo.cemaden.gov.br/
17:24:32  206  1,48 s  text/html;charset=utf-8    0 redir.  65.536 B
  https://www.gov.br/cemaden/pt-br/rede-observacional/perguntas-frequentes
17:24:37  404  0,42 s  text/html;charset=UTF-8    0 redir.      68 B
  https://sws.cemaden.gov.br/PED/api/openapi.json
17:24:38  404  0,43 s  text/html;charset=UTF-8    0 redir.      68 B
  https://sws.cemaden.gov.br/PED/api/swagger.json
17:24:40  206  0,45 s  text/javascript            0 redir.     539 B
  https://sws.cemaden.gov.br/PED/api/ui/swagger-initializer.js
17:24:47  404  0,45 s  application/json           0 redir.       0 B
  https://sws.cemaden.gov.br/PED/rest/swagger.json
17:24:50  206  0,69 s  application/json           0 redir.  38.057 B
  https://sws.cemaden.gov.br/PED/api/ui/swagger.json
17:25:08  400  0,43 s  application/json           0 redir.      53 B
  https://sws.cemaden.gov.br/PED/rest/pcds-cadastro/cidades?uf=RJ
  (sem token)
17:25:24  405  0,56 s  (vazio)                    0 redir.       0 B
  GET https://sgaa.cemaden.gov.br/SGAA/rest/controle-token/tokens
17:25:24  404  0,42 s  (vazio)                    0 redir.       0 B
  https://sws.cemaden.gov.br/PED/rest/controle-token/tokens
17:25:25  206  0,73 s  text/html                  2 redir.   4.027 B
  https://sgaa.cemaden.gov.br/
  -> /SGAA/api/ui -> https://sgaa.cemaden.gov.br/SGAA/api/ui/
17:25:28  206  0,43 s  application/json           0 redir.   3.584 B
  https://sgaa.cemaden.gov.br/SGAA/api/ui/swagger.json
17:25:46  206  1,15 s  text/html                  2 redir.  36.189 B
  https://www.gov.br/cemaden/pt-br/acesso-a-informacao/dados-abertos
  -> http://www.cemaden.gov.br/mapainterativo/
  -> http://www2.cemaden.gov.br/mapainterativo/
17:25:47  206  1,65 s  text/html;charset=utf-8    0 redir.  65.536 B
  https://www.gov.br/cemaden/pt-br/rede-observacional
```

Corpo literal da resposta 400 sem token:

```json
{"Alerta": "O parâmetro token não pode ser vazio!"}
```

A resposta 405 indica que a rota de token existe, mas não aceita `GET`. A
especificação do SGAA declara `POST` com credenciais no corpo. Esse `POST` não
foi executado.

### 3.2. INMET

Instituto Nacional de Meteorologia (INMET).

```text
17:26:02  200  1,85 s  text/html; charset=UTF-8   0 redir.  59.868 B
  https://portal.inmet.gov.br/paginas/catalogoaut
17:26:04  404  1,83 s  text/html; charset=UTF-8   0 redir.  59.385 B
  https://portal.inmet.gov.br/manual/manual-de-uso-da-api-esta%C3%A7%C3%B5es
17:26:06  200  1,35 s  application/json; charset=utf-8  0 redir. 264.503 B
  https://apitempo.inmet.gov.br/estacoes/T
17:26:07  206  0,59 s  text/html                  0 redir.   2.300 B
  https://bdmep.inmet.gov.br/
17:26:16  204  0,57 s  (vazio)                    0 redir.       0 B
  https://apitempo.inmet.gov.br/estacao/2026-12-12/2026-12-13/A652
17:26:21  204  0,57 s  (vazio)                    0 redir.       0 B
  https://apitempo.inmet.gov.br/estacao/2026-12-12/2026-12-13/A621
17:26:21  204  0,56 s  (vazio)                    0 redir.       0 B
  https://apitempo.inmet.gov.br/estacao/2026-11-01/2026-11-01/A652
17:26:22  204  0,57 s  (vazio)                    0 redir.       0 B
  https://apitempo.inmet.gov.br/estacao/2024-01-10/2024-01-10/A601
17:26:23  404  0,58 s  text/plain; charset=utf-8  0 redir.      79 B
  https://apitempo.inmet.gov.br/estacao/dados/2026-12-12
17:26:23  204  0,59 s  (vazio)                    0 redir.       0 B
  https://apitempo.inmet.gov.br/estacao/dados/2026-12-12/1200
17:26:32  200  1,62 s  text/html; charset=UTF-8   0 redir.  59.402 B
  https://portal.inmet.gov.br/manual
17:26:58  206  0,58 s  text/plain; charset=utf-8  0 redir.      16 B
  https://apitempo.inmet.gov.br/token/estacao/2026-12-12/2026-12-12/A652/
  INVALIDO
17:27:05  000  0,56 s  (conexão resetada pela origem)
  HEAD https://portal.inmet.gov.br/uploads/dadoshistoricos/2025.zip
17:27:06  000  0,56 s  (conexão resetada pela origem)
  HEAD https://portal.inmet.gov.br/uploads/dadoshistoricos/2026.zip
17:27:11  000  0,56 s  (conexão resetada pela origem)
  GET de 1 byte em .../dadoshistoricos/2026.zip
```

Corpo literal da rota com token inválido:

```text
CHAVE INVÁLIDA!
```

Observações:

- As páginas do portal e do BDMEP (Banco de Dados Meteorológicos) são
  aplicações JavaScript. O HTML recebido não traz o conteúdo documental.
- O BDMEP carrega um script de proteção anti-robô (`/TSbd/...`). Não houve
  tentativa de contorno.
- Depois de três resets nos arquivos históricos, não houve nova tentativa.

## 4. Achados técnicos

### 4.1. CEMADEN — Plataforma de Entrega de Dados (PED)

- **Contrato:** Swagger 2.0, "Plataforma de Entrega de Dados (PED)",
  versão 2.0.2, `basePath` `/PED/rest/`, com 15 rotas `GET`.
- **Autenticação:** todas as rotas declaram o parâmetro obrigatório `token`
  no cabeçalho, descrito como JWT (JSON Web Token) obtido em
  `/controle-token/tokens`.
- **Emissão do token:** o Sistema de Gestão de Autenticação e Autorização
  (SGAA), versão 0.0.6, declara `POST /controle-token/tokens`, com "objeto
  contendo as credenciais do usuário" no corpo.
- **Rotas relevantes para precipitação** (todas exigem token):
  - `/pcds/pcds-dados-recentes`: dados das últimas 3 horas;
  - `/pcds-acum/acumulados-recentes`: acumulados a partir dos últimos dados
    da estação;
  - `/pcds-acum/acumulados-historicos`: acumulados numa data de referência;
    a especificação dá o exemplo `acc1hr=5.0` como 5 mm na última hora;
  - `/pcds-cadastro/estacoes` e `/pcds-cadastro/dados-cadastrais`:
    inventário.
- **Rede homologada:** `rede=11` (CEMADEN), conforme a especificação.
- **Mapa interativo:** o download mensal por UF (Unidade Federativa) exige
  "Confirmação de segurança" (CAPTCHA). Não foi usado.
- **Dados brutos:** a página institucional declara que os dados do mapa "não
  passaram por nenhum tratamento" e podem conter inconsistências.
- **Fuso:** todos os dados do CEMADEN são declarados em UTC.

### 4.2. CEMADEN — cadência variável por regime de precipitação

A página institucional dos pluviômetros automáticos declara dois regimes de
transmissão:

- **Com chuva:** a estação transmite acumulados, em milímetros, a cada
  10 minutos.
- **Sem chuva:** a estação se conecta só uma vez por hora e envia o
  acumulado de 0 mm dos últimos 60 minutos.

Essa cadência é documental. Nenhum payload foi recebido para confirmá-la.

Implicações para um futuro modelo de frescor e disponibilidade:

- **Lacuna de 10 minutos não é falha.** Em regime seco, a ausência de
  registros de 10 minutos é o comportamento esperado.
- **Ausência não é zero.** Antes de chegar o relatório horário, a ausência
  de dado não autoriza inferir 0 mm. O zero só existe quando a estação o
  transmite.
- **O limiar de atraso depende do regime.** Um slot fixo de 10 minutos
  marcaria toda estação seca como atrasada. Um limiar fixo de 60 minutos
  esconderia falhas durante a chuva. O modelo precisa de um limiar ligado ao
  último regime observado, mais uma tolerância.
- **Falha provável:** mais de 60 minutos sem nenhuma transmissão, mais a
  tolerância, é o primeiro sinal de estação inoperante em qualquer regime.
- **Janelas não se misturam.** Incrementos de 10 minutos e acumulados de
  60 minutos são janelas diferentes. A agregação precisa declarar a janela,
  conforme a regra A4 dos relatórios anteriores.
- **A transição de regime é ambígua.** O início da chuva pode chegar antes
  do relatório horário seco que o precede. A ordenação deve usar o instante
  de observação, não o de chegada.

Nada disso foi implementado. É requisito para quando houver fonte aprovada.

### 4.3. INMET — inventário aberto

- **Rota:** `GET https://apitempo.inmet.gov.br/estacoes/T`, sem token,
  HTTP 200.
- **Campos:** `CD_DISTRITO`, `CD_ESTACAO`, `CD_OSCAR`, `CD_SITUACAO`,
  `CD_WSI`, `DC_NOME`, `DT_FIM_OPERACAO`, `DT_INICIO_OPERACAO`,
  `FL_CAPITAL`, `SG_ENTIDADE`, `SG_ESTADO`, `TP_ESTACAO`, `VL_ALTITUDE`,
  `VL_LATITUDE`, `VL_LONGITUDE`.
- **Total:** 678 estações automáticas: 557 `Operante` e 121 `Pane`.
- **Estado do Rio de Janeiro:** 25 estações, todas `Operante`.
- **IDs estáveis:** `CD_ESTACAO` (exemplo: `A652`) e o identificador WIGOS
  (WMO Integrated Global Observing System, sistema global integrado de
  observação da Organização Meteorológica Mundial) em `CD_OSCAR`.

Estações do município do Rio de Janeiro:

- `A602` Rio de Janeiro — Marambaia;
- `A621` Rio de Janeiro — Vila Militar;
- `A636` Rio de Janeiro — Jacarepaguá;
- `A652` Rio de Janeiro — Forte de Copacabana.

Outras estações da Região Metropolitana presentes no inventário:

- `A601` Seropédica — Ecologia Agrícola;
- `A603` Duque de Caxias — Xerém;
- `A627` Niterói.

Este documento registra apenas metadados de inventário. Nenhum payload de
observação foi recebido.

### 4.4. INMET — exigência de token como evidência operacional

A exigência de token do INMET é classificada como **evidência operacional**,
não como confirmação documental oficial.

O que foi observado diretamente:

- a rota sem token `/estacao/{inicio}/{fim}/{estacao}` devolveu HTTP 204,
  sem corpo, em quatro combinações de estação e data, inclusive 2024;
- a rota `/token/estacao/.../{token}` devolveu o texto `CHAVE INVÁLIDA!`
  para um token deliberadamente inválido.

O que **não** foi confirmado:

- nenhum documento oficial do INMET descrevendo o token foi localizado; o
  endereço do manual registrado no DT-04B devolveu 404;
- o padrão da rota com token e o canal de solicitação por e-mail vêm de
  fonte de terceiros (README do pacote INMET.jl), não do INMET;
- não há prova de que o 204 signifique "token exigido". O comportamento é
  consistente com essa leitura, mas a origem não o declara.

## 5. Gates jurídicos

### 5.1. Categorias usadas

Três categorias distintas, que não se equivalem:

- **Licença não localizada:** nenhuma licença específica do conjunto de
  dados foi encontrada nas páginas consultadas.
- **Autorização não confirmada:** nenhum documento autoriza, de forma
  expressa, uso comercial ou redistribuição de fixtures.
- **Proibição expressa:** um documento que vede o uso pretendido.

Só uma proibição expressa justificaria `FAIL` jurídico. As duas primeiras
categorias levam a `HOLD`.

### 5.2. Classificação

- **CEMADEN, licença dos dados:** não localizada.
- **CEMADEN, uso comercial:** autorização não confirmada.
- **CEMADEN, redistribuição de fixtures:** autorização não confirmada.
- **CEMADEN, proibição expressa:** não localizada.
- **INMET, licença dos dados:** não localizada. Há apenas a declaração de que
  os dados são "públicos e gratuitos", registrada no DT-04B.
- **INMET, uso comercial:** autorização não confirmada.
- **INMET, redistribuição de fixtures:** autorização não confirmada.
- **INMET, proibição expressa:** não localizada.

Uma busca indicou que o conteúdo do site do CEMADEN estaria sob a licença
Creative Commons Atribuição-SemDerivações 3.0. Essa indicação não foi
verificada no reteste. Mesmo se confirmada, ela trataria do conteúdo do site,
não do conjunto de dados.

Resultado: as duas fontes estão em `HOLD` jurídico, não em `FAIL`.

## 6. Matriz de critérios

### 6.1. CEMADEN

- **Origem alcançável:** `PASS`.
- **Contrato de API:** `PASS`. Especificação Swagger da PED publicada.
- **Acesso às observações:** `HOLD`. Exige token com credenciais de usuário.
- **Inventário e IDs estáveis:** `NOT TESTED`. O inventário exige token.
- **Precipitação observada:** documental; payload não observado.
- **Unidade:** milímetros, documental.
- **Janela de acumulação:** 10 minutos com chuva e 60 minutos sem chuva,
  documental. A PED expõe acumulados como `acc1hr`.
- **Zero e ausência:** parcial e documental. Ver seção 4.2.
- **Atualidade:** rota de dados recentes cobre 3 horas; latência não medida.
- **Flags de qualidade:** `NOT TESTED`. Dados do mapa declarados brutos.
- **Licença:** não localizada. `HOLD` jurídico.
- **Uso comercial e fixtures:** autorização não confirmada. `HOLD` jurídico.
- **Atribuição:** indefinida.

### 6.2. INMET

- **Origem alcançável:** `PASS`.
- **Contrato de API:** `HOLD`. Manual oficial não localizado (404).
- **Acesso às observações:** `HOLD`. Token exigido, por evidência
  operacional.
- **Inventário e IDs estáveis:** `PASS`. `CD_ESTACAO` e WIGOS; 25 estações
  no estado do Rio de Janeiro.
- **Precipitação observada:** `NOT TESTED`.
- **Unidade:** `NOT TESTED`.
- **Janela de acumulação:** `NOT TESTED`.
- **Zero e ausência:** `NOT TESTED`.
- **Atualidade:** `NOT TESTED`. Arquivos históricos anuais inacessíveis
  (conexão resetada).
- **Flags de qualidade:** `NOT TESTED`.
- **Licença:** não localizada. `HOLD` jurídico.
- **Uso comercial e fixtures:** autorização não confirmada. `HOLD` jurídico.
- **Atribuição:** indefinida.

## 7. Impedimentos

1. **Credencial, nas duas fontes.** O CEMADEN exige conta de usuário no
   SGAA. O INMET exige token, por evidência operacional; o canal citado em
   fonte de terceiros é `cadastro.act@inmet.gov.br`. Agentes não solicitam
   nem manipulam credenciais. A decisão é do fundador.
2. **Autorização de uso, nas duas fontes.** Mesmo com acesso técnico,
   falta autorização escrita para uso comercial e redistribuição de
   fixtures. O caminho é perguntar à própria fonte. Se não houver resposta,
   um pedido pela Lei de Acesso à Informação (LAI), no Fala.BR, é gratuito.
3. **Endpoints desatualizados no DT-04B.** O manual do INMET listado na
   seção 9.2 devolve 404, e a rota pública `/estacao/...` não entrega dados.
   O DT-04B não foi editado; a correção fica registrada aqui.

## 8. Decisão

- **CEMADEN:** `HOLD` técnico e `HOLD` jurídico. Não adotar.
- **INMET:** `HOLD` técnico e `HOLD` jurídico. Não adotar.
- **M03:** não iniciado. Nenhum adaptador, mapa, fixture, tipo, normalização,
  quadro HPM-D48 ou integração foi criado.
- **Reabertura:** só depois de token obtido pelo fundador e de autorização
  escrita de uso, ou de licença localizada que cubra o uso pretendido.

## 9. Custos e impacto operacional

- Custo incremental na AWS: **US$ 0**.
- Nenhuma alteração na AWS, no GCP, em deploy, banco, migration, cron SMTR,
  T0 ou núcleo H16.
- Nenhuma GPU.
- Os relatórios anteriores do Smart Climate não foram editados.

## 10. Fontes

Origens consultadas no reteste: os endereços listados na seção 3.

Fonte de terceiros usada só para o padrão da rota com token do INMET e o
canal de solicitação:

```text
https://github.com/JuliaClimate/INMET.jl
```
