# NAUTAM-DT-04B — Smart Climate: fontes alternativas

**PT** | [English](../en/nautam-live-climate-sources.md)

## 1. Resultado executivo

Nenhuma das quatro fontes candidatas passou por todos os critérios científicos,
técnicos e jurídicos da vertical operacional.

Classificação final, na ordem obrigatória:

1. **CEMADEN:** `NOT TESTED` por bloqueio de rede do sandbox. Latência
   documental: `QUASE TEMPO REAL`.
2. **INMET:** `NOT TESTED` por bloqueio de rede do sandbox. API automática:
   `QUASE TEMPO REAL` condicional; BDMEP: `HISTÓRICA`.
3. **NOAA MADIS:** `HOLD`. Latências documentais: `QUASE TEMPO REAL` e
   `HISTÓRICA`. Restrições variam por provedor e a cobertura útil no Rio de
   Janeiro não foi comprovada.
4. **NOAA ISD:** `FAIL` operacional e `HISTÓRICA`. O produto deixou de receber
   atualizações em agosto de 2025.

Como nenhuma fonte recebeu `PASS`, M03 não foi iniciado. Não foram criados
adaptador, mapa, fixtures, quadro harmônico ou integração operacional.

O relatório negativo do Alerta Rio em `docs/pt/nautam-live-clima.md` permanece
inalterado.

## 2. Base, escopo e método

A investigação partiu de
`main@1f1de89389bb44bb987955a8cfdf684b0c15af50`, merge da PR #71.

A qualificação foi sequencial. Cada candidata foi investigada somente depois de
a anterior não passar o gate. Não foram usadas previsões, reanálises ou campos
interpolados como substitutos de observações físicas.

A ordem CEMADEN, INMET, NOAA MADIS e NOAA ISD é a ordem específica aprovada
para a NAUTAM-DT-04B. Ela substitui, somente nesta investigação, a fila genérica
anterior registrada no backlog do Nautam Live. PNBOIA e SPTrans não foram
avaliadas, porque não pertencem à sequência desta entrega. A especificação
histórica não foi alterada silenciosamente.

Para cada fonte foram buscados:

- endpoint e resposta HTTP real;
- documentação e contrato;
- licença aplicável aos dados;
- permissão para uso comercial e fixtures;
- identificadores de estação;
- unidade e janela de precipitação;
- distinção entre zero, ausência, nulo e erro;
- frequência, latência e histórico;
- flags de qualidade;
- limites e autenticação;
- cobertura no município, Região Metropolitana e estado do Rio de Janeiro.

As consultas foram minimizadas. Não houve tentativa de contornar CAPTCHA,
proxy, autenticação ou restrição técnica.

## 3. Limitação comum de rede — B1

O proxy do sandbox bloqueou as conexões aos domínios das quatro candidatas. O
resultado recorrente foi:

```text
HTTP do proxy: 403 Forbidden
Servidor: squid
Erro: CONNECT tunnel failed
Código HTTP da origem: 000
IP remoto da origem: não observado
```

Esse resultado não foi tratado como indisponibilidade da fonte. Quando não havia
outro impedimento documental conclusivo, a classificação operacional ficou
`NOT TESTED`.

Os endpoints exatos para repetição posterior em GitHub Codespaces estão na
seção 9.

## 4. Candidato 1 — CEMADEN

### 4.1. Classificação

- **Gate:** `NOT TESTED`.
- **Latência documental:** `QUASE TEMPO REAL`.
- **Latência medida:** `NOT TESTED`.
- **Licença:** `HOLD`.
- **Fixtures:** não autorizadas nesta etapa.

O Centro Nacional de Monitoramento e Alertas de Desastres Naturais (CEMADEN)
descreve pluviômetros automáticos que medem chuva em milímetros, acumulam dados
a cada dez minutos e os enviam para visualização em tempo praticamente real.

O material institucional também informa que o mapa permite consulta e download
de dados observacionais. Isso demonstra finalidade pública, mas não substitui
licença explícita para uso comercial e redistribuição de fixtures.

### 4.2. HTTP obtido

Foram consultados os endereços fornecidos no escopo e o mapa institucional:

```text
https://sws.cemaden.gov.br/
https://www2.cemaden.gov.br/pluviometros-automatico/
https://www.cemaden.gov.br/mapainterativo/
```

Todas as conexões foram bloqueadas pelo túnel do sandbox antes da origem. Não se
observou resposta, redirecionamento, conteúdo ou autenticação do CEMADEN.

### 4.3. Matriz CEMADEN

- **Endpoint por estação:** `NOT TESTED`. Não foi confirmado contrato público de
  API.
- **Documentação de API:** `HOLD`. Há documentação institucional do mapa, não um
  esquema versionado de API.
- **Licença dos dados:** `HOLD`. Nenhuma licença específica do conjunto foi
  localizada.
- **Uso comercial:** `HOLD`. Público, gratuito ou baixável não comprova
  redistribuição comercial.
- **IDs estáveis:** `NOT TESTED`. Não houve acesso ao inventário.
- **Unidade:** milímetros, conforme material institucional; campo real não
  observado.
- **Janela:** dez minutos declarados; sem confirmação de bloco, janela móvel ou
  incremento.
- **Zero, ausência, nulo e erro:** `NOT TESTED`. Sem esquema ou payload
  real, não foi possível distinguir 0 mm, nulo, campo ausente, falha HTTP,
  timeout ou resposta inválida.
- **Frequência:** dez minutos declarados; publicação e atraso não medidos.
- **Latência:** “tempo praticamente real” documental; sem SLA numérico.
- **Histórico:** consulta e download são descritos, mas período e granularidade
  não foram confirmados.
- **Flags de qualidade:** `NOT TESTED`.
- **Limites:** `HOLD`; nenhuma cota oficial foi localizada.
- **Autenticação:** `NOT TESTED`.
- **Rio/RMRJ/RJ:** `NOT TESTED`. Há iniciativas de expansão no estado, mas não
  inventário operacional validado.

### 4.4. Decisão CEMADEN

O CEMADEN não pode receber `PASS` nem `FAIL` neste ambiente. O teste em
Codespaces deve obter o inventário, uma resposta real e os termos aplicáveis aos
dados antes de qualquer fixture.

## 5. Candidato 2 — INMET

### 5.1. Classificação

- **Gate:** `NOT TESTED`.
- **Estações automáticas:** `QUASE TEMPO REAL` condicional, com cadência horária
  documental.
- **BDMEP:** `HISTÓRICA`.
- **Licença:** `HOLD`.
- **Fixtures:** não autorizadas nesta etapa.

O Instituto Nacional de Meteorologia (INMET) declara que dados meteorológicos
são públicos, gratuitos e disponíveis pelo portal. A mesma documentação informa
que estações automáticas captam dados a cada hora.

Essas declarações não identificam uma licença específica que autorize
inequivocamente uso comercial, modificação e redistribuição das observações.

### 5.2. HTTP obtido

Foram consultados:

```text
https://portal.inmet.gov.br/paginas/catalogoaut
https://bdmep.inmet.gov.br/
https://apitempo.inmet.gov.br/estacoes/T
```

As conexões foram bloqueadas pelo túnel do sandbox. Nenhum payload da API,
inventário de estações ou tela do BDMEP foi recebido da origem.

### 5.3. Matriz INMET

- **Endpoint operacional:** `NOT TESTED`. A base `apitempo.inmet.gov.br` é
  conhecida, mas não respondeu neste ambiente.
- **Documentação:** `HOLD`. Existe manual oficial, inacessível nesta sessão.
- **Licença dos dados:** `HOLD`. “Público e gratuito” não define licença de
  redistribuição.
- **Uso comercial e fixtures:** `HOLD`.
- **IDs estáveis:** `NOT TESTED`. O campo esperado é `CD_ESTACAO`, mas o
  inventário não foi validado.
- **Unidade:** milímetros são usados pelo portal; campo concreto não observado.
- **Janela:** `HOLD`. A cadência horária não prova a semântica do acumulado.
- **Zero, ausência, nulo e erro:** `NOT TESTED`. Sem payload real e manual
  acessível, não foi possível distinguir 0 mm, nulo, campo ausente, marcador
  textual, falha HTTP, timeout ou resposta inválida.
- **Frequência:** horária para estações automáticas, conforme documentação.
- **Latência:** `HOLD`. Não há SLA nem medição própria.
- **Histórico:** BDMEP confirmado documentalmente para séries diárias; produto
  `HISTÓRICO`, com atualização que pode chegar a 90 dias.
- **Flags de qualidade:** `NOT TESTED`.
- **Limites:** `HOLD`; nenhuma cota ou regra `429` foi confirmada.
- **Autenticação:** `NOT TESTED`.
- **Rio/RMRJ/RJ:** `NOT TESTED`; nenhum código foi assumido de memória.

### 5.4. Decisão INMET

A API automática só poderá passar após resposta `2xx`, contrato atual, licença
dos dados, inventário do Rio de Janeiro e semântica inequívoca da precipitação.
O BDMEP, isoladamente, não pode receber `PASS` operacional por ser histórico.

## 6. Candidato 3 — NOAA MADIS

### 6.1. Classificação

- **Gate:** `HOLD`.
- **Endpoint operacional:** `NOT TESTED` por bloqueio de rede.
- **Latências:** `QUASE TEMPO REAL` e `HISTÓRICA`.
- **Licença:** depende da rede e do provedor.
- **Fixtures:** bloqueadas até escolher subconjunto com distribuição integral.

O Meteorological Assimilation Data Ingest System (MADIS) da National Oceanic and
Atmospheric Administration (NOAA) agrega dados governamentais, privados e de
voluntários. Ele não pode ser tratado como um único conjunto irrestrito.

### 6.2. HTTP obtido

Foram consultados o portal, o domínio de dados e diretórios públicos declarados:

```text
https://madis.ncep.noaa.gov/
https://madis-data.ncep.noaa.gov/
https://madis-data.ncep.noaa.gov/madisPublic1/data/
```

O túnel bloqueou as conexões antes da NOAA. Não foi possível listar ou baixar um
arquivo NetCDF.

### 6.3. Matriz MADIS

- **Documentação:** `PASS` documental para banco, formatos, variáveis, controle
  de qualidade e restrições.
- **Endpoint:** `PASS` documental e `NOT TESTED` operacional.
- **Autenticação:** `HOLD`. A NOAA possui processo de solicitação de conta e
  também diretórios apresentados como públicos; o comportamento real não foi
  confirmado.
- **Limites:** `HOLD`; nenhuma cota pública foi confirmada.
- **Frequência:** METAR contínuo; ciclos de processamento de cinco minutos.
  Mesonets variam entre provedores.
- **Latência:** média documental próxima de oito minutos após recebimento, sem
  SLA por estação.
- **Histórico:** preservação documental desde 1º de julho de 2001.
- **IDs:** estrutura documentada; estabilidade no Rio não confirmada.
- **Cobertura:** global para METAR e menção à rede PCDINPE no Brasil. Cobertura
  útil no Rio/RMRJ/RJ não foi comprovada.
- **Unidade:** precipitação documentada em metros; integração exigiria conversão
  explícita para milímetros.
- **Janela:** `HOLD`. Há variáveis de 5 minutos, 1, 3, 6 e 24 horas, além de
  total; a semântica varia por provedor.
- **Zero, ausência, nulo e erro:** `HOLD` até inspecionar `_FillValue`,
  `missing_value`, zero legítimo e flags QC em arquivo real. Falha de
  transporte, arquivo ausente ou NetCDF inválido deve permanecer erro, nunca
  zero.
- **Flags QC:** `PASS` documental. Há indicadores de rejeição, questionamento,
  intervenção, interpolação e correção.
- **Licença geral:** `HOLD`. A categoria de distribuição é definida por
  provedor.
- **Uso comercial e fixtures:** `HOLD`. A ausência de restrições do subconjunto
  METAR não libera todas as redes MADIS nem comprova que observações de chuva no
  Rio possam ser redistribuídas como fixtures.
- **Redistribuição:** somente redes de distribuição integral podem ser
  candidatas. Outras categorias proíbem redistribuição ou publicação.
- **MADIS METAR:** documentado como sem restrições, mas precipitação e estações
  adequadas no Rio não foram verificadas.

### 6.4. Decisão MADIS

MADIS permanece `HOLD`. Uma investigação posterior poderia limitar o escopo a
MADIS METAR, mas isso não comprova que existam estações suficientes, janela
comum e precipitação elegível no Rio de Janeiro.

## 7. Candidato 4 — NOAA ISD

### 7.1. Classificação

- **Gate:** `FAIL` operacional.
- **Latência:** `HISTÓRICA`.
- **Endpoint:** `NOT TESTED` por bloqueio de rede.
- **Motivo conclusivo:** produto sem atualizações desde agosto de 2025.

O Integrated Surface Database (ISD), também publicado como Global Hourly, foi
substituído pelo Global Historical Climatology Network hourly (GHCNh). O NCEI
informa que o ISD chegou ao fim de vida em 29/08/2025 e não recebe novas
atualizações.

O GHCNh está fora da lista desta sprint e não foi adotado silenciosamente.

### 7.2. HTTP obtido

Foram consultados:

```text
https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database
https://www.ncei.noaa.gov/data/global-hourly/access/2026/
https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv
```

A consulta ao diretório de 2026 foi uma verificação negativa de atualizações
posteriores ao fim de vida, não a indicação de um arquivo histórico válido.
Todas as conexões foram bloqueadas pelo túnel, sem resposta da origem.

### 7.3. Matriz ISD

- **Operação atual:** `FAIL`; sem novas atualizações.
- **Natureza temporal:** `HISTÓRICA`.
- **Frequência operacional:** não aplicável após o fim do produto. Antes do
  encerramento, as observações eram horárias ou sinóticas e o arquivo era
  atualizado diariamente.
- **Latência operacional:** não aplicável; não há fluxo atual para o Nautam
  Live.
- **Documentação:** `PASS`.
- **Histórico:** `PASS` documental, com cobertura variável desde o início do
  século XX.
- **IDs:** combinação `USAF + WBAN`; inventário não recebido nesta sessão.
- **Rio:** documentos do NCEI confirmam estações meteorológicas SBGL e SBRJ, mas
  IDs ISD, continuidade e precipitação não foram validados.
- **Unidade:** grupos `AA1` a `AA4` codificam profundidade em décimos de
  milímetro.
- **Janela:** variável por observação. `AA1` significa primeira ocorrência, não
  janela fixa.
- **Zero e ausência:** o formato separa zero, traço, sentinela `9999`, grupo
  ausente e erro de transporte; faltou fixture real para validar o parser.
- **Flags QC:** documentadas, com códigos por ocorrência.
- **Licença:** política geral NCEI é aberta para dados federais, mas o ISD reúne
  fontes internacionais com possíveis condições adicionais.
- **Uso comercial e fixtures:** `HOLD` para a série brasileira específica.
- **Autenticação e limites:** `NOT TESTED` e `HOLD`, respectivamente.

### 7.4. Decisão ISD — B2

Mesmo que endpoint, licença e estações fossem confirmados, uma fonte encerrada e
somente histórica não pode receber `PASS` para o Nautam Live. O resultado
operacional permanece `FAIL`.

## 8. Matriz comparativa final

### 8.1. CEMADEN

- Gate: `NOT TESTED`.
- Classe: `QUASE TEMPO REAL` documental.
- Bloqueio principal: rede, contrato de API e licença dos dados.
- Implementação: não autorizada.

### 8.2. INMET

- Gate: `NOT TESTED`.
- Classe: automática `QUASE TEMPO REAL` condicional; BDMEP `HISTÓRICA`.
- Bloqueio principal: rede, semântica do acumulado e licença dos dados.
- Implementação: não autorizada.

### 8.3. NOAA MADIS

- Gate: `HOLD`.
- Classe: `QUASE TEMPO REAL` e `HISTÓRICA`.
- Bloqueio principal: restrições por provedor e cobertura no Rio não verificada.
- Implementação: não autorizada.

### 8.4. NOAA ISD

- Gate: `FAIL` operacional.
- Classe: `HISTÓRICA`.
- Bloqueio principal: fim de vida em agosto de 2025.
- Implementação: proibida por B2.

### 8.5. Conclusão

Nenhuma fonte passou. A investigação termina aqui, sem ampliar indefinidamente o
escopo para GHCNh, outras redes NOAA ou fontes estaduais.

## 9. Endpoints para GitHub Codespaces — B1

Os testes posteriores devem registrar status, redirecionamentos, tipo de
conteúdo, tamanho e instante da consulta. Não devem contornar autenticação ou
CAPTCHA.

### 9.1. CEMADEN

```text
https://sws.cemaden.gov.br/
https://www2.cemaden.gov.br/pluviometros-automatico/
https://www.cemaden.gov.br/mapainterativo/
https://mapainterativo.cemaden.gov.br/
https://www.gov.br/cemaden/pt-br/rede-observacional/perguntas-frequentes
```

Verificar inventário, payload, IDs, unidade, janela, flags, autenticação, limites
e licença do conjunto.

### 9.2. INMET

```text
PORTAL=https://portal.inmet.gov.br
API=https://apitempo.inmet.gov.br
GET $PORTAL/paginas/catalogoaut
GET $PORTAL/manual/manual-de-uso-da-api-esta%C3%A7%C3%B5es
GET $API/estacoes/T
GET $API/estacao/{DATA_INICIAL}/{DATA_FINAL}/{CD_ESTACAO}
GET https://bdmep.inmet.gov.br/
```

O código da estação deve vir do inventário real. Não assumir identificadores de
memória.

### 9.3. NOAA MADIS

```text
DOC=https://madis.ncep.noaa.gov
DATA=https://madis-data.ncep.noaa.gov/madisPublic1/data
GET $DOC/madis_restrictions.shtml
GET $DOC/mesonet_providers.shtml
GET $DOC/madis_metar.shtml
GET $DOC/madis_sfc_qc.shtml
GET $DATA/point/metar/netcdf/
GET $DATA/LDAD/mesonet/netCDF/
```

Começar pelo índice e por um arquivo pequeno. Confirmar provedor, categoria de
distribuição, `stationId`, coordenadas, precipitação, unidade, janela e QC.

### 9.4. NOAA ISD

```text
NCEI=https://www.ncei.noaa.gov
GET $NCEI/pub/data/noaa/isd-history.csv
GET $NCEI/pub/data/noaa/isd-format-document.pdf
GET $NCEI/data/global-hourly/access/2025/{USAF_WBAN}.csv
GET $NCEI/operating-system-upgrade-outage
```

Esses testes servem apenas para histórico e fixtures, não para reabrir o gate
operacional do ISD.

## 10. M03 — implementação condicionada

**Status: não iniciada.**

Sem fonte `PASS`, não foram criados:

- adaptador;
- configuração climática;
- tipos climáticos;
- mapa de estações;
- fixtures;
- normalização;
- quadro HPM-D48;
- testes de reconstrução;
- integração com ingestão, API, dashboard ou banco.

H16, Omnigrid e HPM-D48 permanecem inalterados.

## 11. A1–A4

- **A1:** nenhum HTML foi raspado e nenhuma API substituta foi adotada.
- **A2:** não houve nova comparação numérica. Sem fonte `PASS`, faixa e fixtures
  reais, repetir a comparação criaria resultados sem base física.
- **A3:** nenhuma fixture foi coletada; regime meteorológico permanece
  indeterminado.
- **A4:** nenhuma janela foi adotada e janelas distintas não foram misturadas.

A comparação analítica de normalização linear, raiz e logarítmica continua
registrada no relatório anterior.

## 12. Custos e impacto operacional

- Custo incremental AWS: **US$ 0**.
- Nova infraestrutura: nenhuma.
- Deploy: nenhum.
- Banco ou migration: nenhum.
- Cron: nenhum.
- Ativação operacional: nenhuma.
- GPU: nenhuma.

## 13. Rastreabilidade

- **M01:** concluído para quatro candidatas, na ordem definida.
- **M02:** nenhuma fonte qualificada; matriz comparativa concluída.
- **M03:** não iniciado por ausência de `PASS`.
- **M04:** este documento complementar foi criado.
- **B1:** bloqueios do sandbox classificados como `NOT TESTED`; endpoints para
  Codespaces registrados.
- **B2:** ISD classificado `HISTÓRICA` e `FAIL` operacional.
- **Relatório Alerta Rio:** preservado sem alterações.
- **SMTR:** workflow, qualificador, testes e documentação não alterados.
- **Produção:** nenhuma mudança.

## 14. Idioma e workflow documental

M04 exige especificamente o documento
`docs/pt/nautam-live-clima-fontes.md`. Por isso, esta entrega não cria uma versão
inglesa fora do escopo aprovado.

O workflow `Documentation Validation` está desativado manualmente no GitHub. Seu
job de paridade já encontraria 3 arquivos em `docs/en` e 5 em `docs/pt` antes
desta PR; o novo documento leva a contagem portuguesa a 6. Reativar esse job
exige uma decisão separada: traduzir o backlog documental acumulado ou revisar a
política de paridade. Esta PR não relaxa o workflow nem altera sua configuração.

## 15. Fontes oficiais consultadas

### CEMADEN

```text
https://sws.cemaden.gov.br/
https://www2.cemaden.gov.br/pluviometros-automatico/
https://educacao.cemaden.gov.br/mapas-interativos-do-cemaden-ciencia-aplicada-na-prevencao-de-desastres/
```

### INMET

```text
https://portal.inmet.gov.br/paginas/catalogoaut
https://portal.inmet.gov.br/servicos/esta%C3%A7%C3%B5es-autom%C3%A1ticas
https://portal.inmet.gov.br/servicos/bdmep-dados-hist%C3%B3ricos
https://portal.inmet.gov.br/sobre-meteorologia
```

### NOAA MADIS

```text
https://madis.ncep.noaa.gov/madis_database.shtml
https://madis.ncep.noaa.gov/madis_restrictions.shtml
https://madis.ncep.noaa.gov/madis_metar.shtml
https://madis.ncep.noaa.gov/madis_qc.shtml
https://madis.ncep.noaa.gov/data_application.shtml
```

### NOAA ISD

```text
https://www.ncei.noaa.gov/operating-system-upgrade-outage
https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database
https://www.ncei.noaa.gov/data-submission/data-licensing
https://www.ncei.noaa.gov/pub/data/noaa/isd-format-document.pdf
```

Conteúdo das fontes foi resumido e reformulado para conformidade com restrições
de licenciamento.
