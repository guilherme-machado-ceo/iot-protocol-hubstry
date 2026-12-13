# NAUTAM-DT-04 — Smart Climate

**PT** | [English](../en/nautam-live-climate.md)

## 1. Estado executivo

**Decisão: HOLD.**

A fonte do Sistema Alerta Rio não passou nos critérios de qualificação em
13/12/2026. A série física por estação é obtida pela própria Prefeitura a partir
de uma página HTML cuja URL fica em segredo. Não foi encontrada uma Interface de
Programação de Aplicações (API) pública documentada para essas observações nem
uma licença explícita aplicável ao conjunto de dados.

A API Dados Rio possui rotas públicas declaradas para precipitação. Porém, elas
entregam um produto espacial derivado em células H3, não a medição original por
estação. O cálculo publicado também pode converter ausência completa de medição
em 0 mm. Essa semântica não permite distinguir chuva zero de observação ausente.

Por consequência, esta sprint não cria:

- adaptador;
- mapa `climate-rio-v0`;
- fixtures;
- quadro climático;
- testes de reconstrução;
- integração com o Nautam Live.

Essa interrupção segue o critério A1. Nenhuma raspagem foi feita e nenhuma fonte
substituta foi integrada silenciosamente.

## 2. Escopo e método

O reconhecimento começou em
`main@e1a941ff131d43e64c5e3a4d29015230058f0658`, após o merge da PR #69,
como solicitado. Durante a execução, a PR #68 foi incorporada à `main`. Antes
do commit desta entrega, a branch avançou por fast-forward para
`main@53450f2e32a8ac298121aa4b7646b95affd18a9b`, sem modificar o conteúdo vindo
da PR #68.

Foram examinados:

- os adaptadores OpenAQ, ONS e SMTR;
- o motor HPM-D48;
- o quadro isolado de mobilidade;
- os repositórios oficiais da Prefeitura do Rio;
- as rotas e consultas publicadas pela API Dados Rio;
- os metadados públicos do conjunto pluviométrico;
- três consultas HTTP minimizadas, sem download de dados.

As consultas HTTP tentaram apenas:

```text
BASE https://api.dados.rio
GET $BASE/docs/
GET $BASE/v2/clima_pluviometro/precipitacao_15min/
GET $BASE/v2/clima_pluviometro/ultima_atualizacao_precipitacao_15min/
```

As três foram bloqueadas pela camada de acesso da sessão com erro de túnel 403.
O bloqueio ocorreu antes de uma resposta confirmada da origem. Portanto, não se
alega HTTP 200, disponibilidade operacional ou conteúdo observado ao vivo.

A existência e o contrato declarativo das rotas foram confirmados no código
oficial da Prefeitura. Conteúdo das fontes foi resumido e reformulado para
respeitar suas condições de licenciamento.

## 3. Reconhecimento da arquitetura Nautam

### 3.1. OpenAQ

O adaptador OpenAQ valida cada resposta com Zod, injeta `fetch`, impõe timeout e
falha de forma isolada por localização. Uma estação só entra quando é fixa,
monitor e possui licença vigente que permita uso comercial e redistribuição.

Esse padrão estabelece que acesso técnico não substitui licença explícita.

### 3.2. ONS

O adaptador do Operador Nacional do Sistema Elétrico (ONS) lê somente a cauda de
um arquivo público, valida unidade e instante e mantém licença e atribuição em
cada observação. A coleta usa HTTP Range para reduzir volume.

Esse padrão estabelece minimização e proveniência por observação.

### 3.3. SMTR

O adaptador da Secretaria Municipal de Transportes (SMTR) é a referência mais
próxima para uma vertical isolada. Ele possui:

- esquema estrito;
- deduplicação determinística;
- tratamento de instantes inválidos, futuros e antigos;
- timeout único para a coleta;
- limite de páginas;
- falha representada como resultado, sem exceção propagada;
- distinção entre valor zero, ausência e erro da fonte.

O quadro de mobilidade mantém mapa fixo, semente própria e canal separado. Um
veículo ausente não desloca os demais canais.

### 3.4. HPM-D48

A eventual vertical climática reutilizará, sem alteração:

- H16 com 159 razões;
- Omnigrid com 318 endereços;
- perfil HPM-D48;
- 48 kHz e 480 amostras por quadro;
- frequência fundamental de 6 kHz;
- 12 canais em bins inteiros;
- PCM de 16 bits;
- receptor Goertzel;
- canal emulado com ruído gaussiano branco aditivo a 20 dB.

Nenhum desses componentes foi modificado nesta sprint.

## 4. Qualificação do Sistema Alerta Rio

### 4.1. Fonte original por estação

O pipeline oficial `prefeitura-rio/pipelines` contém a tarefa de ingestão
pluviométrica. A tarefa:

1. busca no cofre interno o segredo `alertario_api`;
2. lê sua chave `url`;
3. faz uma requisição HTTP;
4. interpreta o corpo como HTML com BeautifulSoup;
5. extrai tabelas com `pandas.read_html`.

A URL da página não está publicada no código. O acesso conhecido é HTML e não
uma API pública documentada. Conforme A1, o Nautam não deve copiar esse processo
nem raspar a página.

O pipeline transforma a coluna `N°` em `id_estacao`. Esse detalhe confirma a
existência de identificadores na origem, mas não fornece uma lista pública,
estável e licenciada para compor um mapa.

### 4.2. Campos e janelas da origem

O pipeline oficial mapeia as seguintes janelas:

- 5, 10, 15 e 30 minutos;
- 1, 2, 3, 4, 6, 12, 24 e 96 horas;
- acumulado mensal.

Os valores `ND` e `-` são transformados em nulo. No caminho legado, valores
negativos também são convertidos em nulo.

A tarefa de origem está programada a cada dois minutos. Isso não prova que as
estações produzam uma nova observação nessa mesma frequência.

### 4.3. Rede de estações

A Plataforma Clima oficial descreve 33 estações de telemetria:

- 26 pluviométricas;
- 5 meteorológicas com chuva, temperatura e umidade;
- 2 completas, que também medem vento e pressão.

Os metadados oficiais descrevem `id_estacao`, nome, endereço, situação,
coordenadas, cota e data de início de operação. A atualização declarada desses
metadados é anual.

Não foi localizada uma resposta pública atual e licenciada que permita medir:

- disponibilidade por estação;
- estabilidade dos identificadores;
- diversidade territorial efetivamente observada;
- frequência real de leituras;
- latência por estação.

### 4.4. Histórico

Os metadados do modelo `taxa_precipitacao_alertario` declaram:

- cobertura desde 1997 até a data corrente;
- registros de 15 em 15 minutos;
- acumulados de 15 minutos, 1, 4, 24 e 96 horas.

O mesmo metadado declara frequência de atualização como “Nunca”, embora o
pipeline operacional tenha agendamento. Essa inconsistência impede tratar o
catálogo como prova de disponibilidade atual.

Não foi confirmado um endpoint histórico público que aceite intervalo de datas
sem autenticação e com licença explícita para redistribuição.

## 5. API Dados Rio derivada

### 5.1. Rotas declaradas

O repositório oficial `prefeitura-rio/api-dados-rio` declara rotas para:

- 15, 30, 60 e 120 minutos;
- 3, 6, 12, 24 e 96 horas;
- última atualização de cada janela.

A rota candidata de 15 minutos é:

`https://api.dados.rio/v2/clima_pluviometro/precipitacao_15min/`

A documentação oficial declarada é:

`https://api.dados.rio/docs/`

A configuração publicada permite leitura anônima e limita clientes anônimos a
60 requisições por minuto. Esse limite é configuração técnica, não acordo de
nível de serviço.

### 5.2. Natureza do produto

A resposta documentada contém precipitação em milímetros por célula H3, com
bairro, estado e cor. O identificador é `id_h3`, não `id_estacao`.

A consulta oficial usa a leitura mais recente de cada estação nos últimos 30
minutos e seleciona o acumulado de 15 minutos. Depois:

1. calcula a distância entre cada célula H3 de resolução 8 e as estações;
2. pondera a precipitação pelo inverso da distância elevado à quinta potência;
3. agrega o resultado por célula;
4. arredonda para duas casas decimais;
5. classifica a intensidade.

O comentário da consulta menciona as três estações mais próximas. Entretanto, o
filtro `ranking < 4` está comentado. O código publicado não limita o cálculo a
três estações.

Portanto, esse endpoint representa uma interpolação espacial derivada. Ele não
atende ao objetivo de mapear sensores físicos reais para canais fixos.

### 5.3. Atualização e cache

O código oficial contém mecanismos distintos, sem comprovar uma cadência
operacional única:

- a coleta da página de origem está agendada a cada dois minutos;
- a ingestão pode disparar a atualização do produto derivado quando encontra
  dados novos;
- existe uma definição de agendamento a cada 15 minutos para o produto, mas sua
  associação ao fluxo está comentada no commit examinado;
- o Swagger declara cache de cinco minutos, mas a escrita publicada no Redis não
  demonstra expiração por esse prazo.

Nenhum desses elementos constitui um SLA. A hipótese inicial de atualização
aproximada a cada cinco minutos não foi confirmada como frequência das
observações físicas nem do produto servido.

### 5.4. Ausência e valor zero

A consulta remove medições nulas do numerador da interpolação. Porém, o
denominador soma os pesos inversos da distância elevada à quinta potência mesmo
para estações preservadas pelo `LEFT JOIN` sem medição. Ausência parcial pode,
portanto, reduzir o resultado. Quando o agregado é nulo, `COALESCE` devolve 0 e
o estado passa a “sem chuva”.

Assim, 0 mm pode significar:

- observação física de precipitação zero;
- resultado interpolado zero;
- ausência completa convertida em zero.

Não existe no contrato publicado um indicador inequívoco que separe esses três
casos. Isso viola o requisito de distinguir precipitação zero de sensor ausente.

### 5.5. Disponibilidade e latência

A API devolve erro 500 quando o cache Redis está ausente, vazio ou inválido. Não
foi localizado SLA público, limite de atraso ou garantia de disponibilidade.

A consulta desta sprint não alcançou a origem devido ao bloqueio de túnel. Não
há medição própria de latência, disponibilidade ou idade dos dados.

## 6. Licença e condições de uso

O Swagger identifica “GPLv3”, e o repositório da API usa GNU General Public
License v3.0 (GPLv3). Essa licença cobre o software publicado.

O repositório de pipelines contém código sob GPLv3 e código sujeito a End-User
License Agreement (EULA, contrato de licença de usuário final). Arquivos
proprietários devem ser identificados por cabeçalho.

Não foi encontrada licença específica do conjunto pluviométrico que confirme:

- reutilização comercial;
- redistribuição das observações;
- publicação de fixtures minimizadas;
- atribuição exigida;
- prazo de retenção permitido.

A apresentação geral de “dados abertos” da Prefeitura não substitui uma licença
aplicável ao conjunto. O campo `terms_of_service` do Swagger está vazio.

**Conclusão jurídica operacional:** acesso público e GPLv3 do código não
concedem, por si só, licença para redistribuir os dados meteorológicos.

## 7. Decisão A1

A1 determina que uma fonte disponível apenas em HTML, sem API ou conjunto com
licença explícita, não seja raspada.

As condições encontradas são exatamente essas:

- origem por estação em HTML;
- URL de origem mantida em segredo;
- nenhuma API pública por `id_estacao` confirmada;
- nenhuma licença de dados explícita;
- endpoint público alternativo com dados H3 derivados e zero ambíguo.

**Resultado: HOLD da implementação dependente.**

## 8. Mapa `climate-rio-v0`

O mapa não foi criado. Selecionar até 12 estações exigiria evidência real sobre:

- IDs estáveis;
- situação operacional;
- disponibilidade e idade das observações;
- distribuição territorial;
- janela de acumulação comum;
- licença de uso e redistribuição.

Essas evidências não estão disponíveis por um endpoint qualificado. Usar células
H3 como se fossem estações ocultaria a natureza derivada do dado.

Quando a fonte for liberada, o mapa deverá manter identidade e canal fixos. Uma
estação ausente deixará seu canal vazio; precipitação observada de 0 mm gerará
tom no piso de amplitude.

## 9. Normalização — A2

A precipitação é assimétrica: zeros são frequentes e extremos são raros. Uma
escala linear pode dedicar pouca resolução à chuva fraca. Uma compressão não
linear aumenta a resolução nessa região, mas amplia o erro físico perto do
limite superior ao aplicar a inversa.

Considere `p` como precipitação, `Pmax` como faixa máxima declarada e:

```text
x = clamp(p / Pmax, 0, 1)
a = 0,1 + 0,9 × f(x)
```

As candidatas reversíveis são:

```text
Linear:       f(x) = x                  e x = f
Raiz:         f(x) = sqrt(x)            e x = f²
Logarítmica:  f(x) = log1p(kx)/log1p(k)
e inversa:    x = expm1(f log1p(k))/k
```

Não foi escolhido `Pmax` nem o parâmetro `k`. Também não foram produzidas
métricas em milímetros para chuva fraca, moderada ou forte. Fazê-lo exigiria uma
faixa inventada ou fixtures não licenciadas, contrariando M01 e A1.

A comparação numérica obrigatória fica bloqueada pelo HOLD. Para removê-lo, a
qualificação deve fornecer:

1. faixa observada e extremos por estação;
2. janela única de acumulação;
3. fixtures reais licenciadas;
4. classes de intensidade aplicáveis à observação por estação;
5. erro em milímetros a 20 dB para linear, raiz e, se pertinente, logarítmica.

A escolha futura deve minimizar o erro físico nas classes de chuva fraca,
moderada e forte sem ocultar saturação. O erro de reconstrução do protocolo será
separado da incerteza metrológica do pluviômetro e da interpolação da fonte.

## 10. Fixtures e regime meteorológico — A3

Nenhuma fixture foi criada. A sessão não recebeu observações ao vivo e não pode
declarar regime sem chuva, chuva fraca ou evento intenso.

O regime meteorológico das fixtures é, portanto, **indeterminado**. Não há valor
não nulo real nem sintético nesta entrega.

Depois da liberação da fonte, cada fixture deverá registrar:

- instante e janela consultada;
- regime observado;
- estações presentes e ausentes;
- licença e atribuição;
- transformação de minimização;
- declaração explícita quando o período não tiver chuva.

Vetores com chuva não observada serão identificados como sintéticos e usados
somente para regressão de intensidade e saturação.

## 11. Janela de acumulação — A4

Nenhuma janela foi adotada no mapa, porque o mapa não existe.

A janela de 15 minutos é a candidata inicial apenas porque:

- o modelo histórico oficial a descreve;
- a API derivada publica essa janela;
- a consulta oficial a usa no produto H3.

Ela não está aprovada para o Nautam. Antes da escolha, é necessário confirmar se
o valor por estação representa janela móvel, blocos fechados ou outra regra de
acumulação.

Uma futura versão não misturará janelas de 5, 15 ou 60 minutos no mesmo mapa.
Todos os 12 canais usarão a mesma janela e a mesma unidade.

## 12. M03 — Adaptador experimental

**Status: bloqueado.**

Nenhum adaptador foi criado. Isso evita codificar contra HTML, endpoint derivado
ou licença desconhecida.

Se o HOLD for removido, o adaptador ficará em arquivo próprio e deverá conter:

- esquema estrito;
- deduplicação por estação e instante;
- ordem total para empates;
- rejeição de futuros;
- marcação de antigos;
- timeout e limite de respostas;
- isolamento de falhas;
- atribuição e licença por observação;
- estados distintos para zero, ausência, nulo e erro.

O adaptador não será conectado a `server/src/live/ingestao.ts` nessa etapa.

## 13. M04 — Quadro harmônico

**Status: bloqueado.**

O quadro futuro será separado e reutilizará apenas primitivas do HPM-D48. Terá:

- até 12 canais fixos;
- namespace de semente próprio;
- PCM e hash SHA-256 reprodutíveis;
- receptor Goertzel;
- estado de saturação;
- erro do protocolo contra o valor representável;
- erro total contra a observação original;
- declaração de canal emulado.

Não haverá alegação de transmissão por rádio, energia, alcance ou validação
física.

## 14. M05 — Validação experimental

**Status: bloqueado.**

Sem fonte qualificada, mapa, normalização ou fixture, não há resultados de:

- recall e precisão;
- erro absoluto médio de amplitude;
- erro absoluto médio em milímetros;
- percentil 99 do erro;
- clipping;
- latência computacional;
- ocupação parcial ou integral;
- comparação linear, raiz e logarítmica.

Nenhum Monte Carlo foi executado. Não há resultado sintético apresentado como
físico.

Os critérios de aceite só serão congelados depois da qualificação. Eles não
constituirão homologação operacional.

## 15. Integração futura, não implementada

Depois da remoção do HOLD, a implementação deverá usar arquivos próprios, por
exemplo:

```text
server/src/live/alertario.ts
server/src/live/clima-config.ts
server/src/live/clima-tipos.ts
server/src/live/clima.ts
server/tests/fixtures/clima/README.md
server/tests/fixtures/clima/*.json
server/tests/unit/live-clima-adaptador.test.ts
server/tests/unit/live-clima.test.ts
```

A integração operacional posterior exigirá deliberação separada para:

- job principal de ingestão;
- endpoint e dashboard;
- persistência e retenção;
- schema e migration;
- flag de ativação;
- monitoramento da fonte.

Nenhuma dessas dependências foi modificada nesta sprint.

## 16. Custos incrementais

O custo incremental mensal na Amazon Web Services (AWS) é **US$ 0**. Esta
entrega faz apenas reconhecimento e documentação no repositório.

Não houve deploy, banco, armazenamento, cron, GPU, tráfego de produção ou nova
infraestrutura.

## 17. Alternativas oficiais, sem implementação

### 17.1. Dados Rio

Fontes oficiais para uma deliberação futura:

- API Dados Rio: `https://api.dados.rio/docs/`;
- visualização de chuva no portal Dados Rio;
- [repositório da API](https://github.com/prefeitura-rio/api-dados-rio);
- [repositório de consultas](https://github.com/prefeitura-rio/queries-datario);
- [repositório de pipelines](https://github.com/prefeitura-rio/pipelines).

A API H3 só pode ser considerada se a vertical aceitar explicitamente um produto
espacial derivado, e se a Prefeitura confirmar licença e semântica de ausência.

### 17.2. INMET

O Instituto Nacional de Meteorologia (INMET) mantém serviços oficiais de
estações automáticas, API e Banco de Dados Meteorológicos para Ensino e Pesquisa
(BDMEP).

- Portal INMET: `https://portal.inmet.gov.br/`;
- serviços INMET: `https://portal.inmet.gov.br/servicos/`.

O INMET não foi implementado. Ele exige qualificação própria de endpoint,
autenticação, cota, unidade, janela e licença do conjunto.

## 18. Matriz de rastreabilidade

- **M00 — reconhecimento:** concluído. OpenAQ, ONS, SMTR, mobilidade e HPM-D48
  foram reconhecidos. Correções da NAUTAM-DEBT-01 preservadas.
- **M01 — fonte:** concluído com resultado HOLD. Origem HTML, API derivada e
  licença insuficiente documentadas.
- **M02 — mapa:** bloqueado. Nenhuma estação foi selecionada sem evidência.
- **M03 — adaptador:** bloqueado. Nenhuma raspagem ou substituição de fonte.
- **M04 — quadro:** bloqueado. H16, Omnigrid e HPM-D48 permanecem intactos.
- **M05 — testes:** bloqueado. Nenhuma fixture ou resultado foi inventado.
- **M06 — especificação:** concluído neste documento.
- **A1 — HTML/licença:** aplicado. HOLD sem raspagem.
- **A2 — assimetria:** funções candidatas comparadas analiticamente; comparação
  numérica em milímetros bloqueada por falta de faixa e fixtures qualificadas.
- **A3 — regime:** indeterminado; nenhuma fixture foi coletada.
- **A4 — acumulado:** nenhuma janela adotada; 15 minutos permanece candidata
  não aprovada.
- **Isolamento:** nenhum arquivo da PR #68, ingestão, H16, Omnigrid, workflow ou
  pesquisa matemática foi alterado.

## 19. Condições para retirar o HOLD

A implementação pode começar somente quando houver evidência oficial para todos
os itens abaixo:

1. endpoint por estação, público e documentado;
2. licença do conjunto permitindo o uso pretendido e fixtures minimizadas;
3. lista estável de IDs e situação das estações;
4. unidade e semântica inequívoca da janela escolhida;
5. distinção entre 0 mm, nulo, ausência e erro;
6. histórico ou janela suficiente para medir disponibilidade e extremos;
7. limite de requisições e autenticação;
8. resposta real acessível no sandbox;
9. atribuição obrigatória;
10. aprovação humana para `climate-rio-v0` e sua faixa.

## 20. Evidências oficiais

As evidências foram consultadas nos commits abaixo:

- `prefeitura-rio/api-dados-rio`
  `6286bab9e1306948edaa4fa92d171f41b615d874`;
- `prefeitura-rio/pipelines`
  `79cf1264eaae19296b7421a87be90e60136abcaa`;
- `prefeitura-rio/queries-datario`
  `0b6b9caf52a23f3aca11e120bf3c8fc383420c9b`;
- `prefeitura-rio/plataforma-clima`
  `5cc64b1703494e6874fe259e4e0d8740ce9d8a26`.

Caminhos principais examinados:

```text
api_dados_rio/v2/clima_pluviometro/urls.py
api_dados_rio/v2/clima_pluviometro/views.py
api_dados_rio/settings/base.py
api_dados_rio/urls.py
pipelines/rj_cor/meteorologia/precipitacao_alertario/tasks.py
pipelines/rj_cor/meteorologia/precipitacao_alertario/schedules.py
pipelines/rj_escritorio/rain_dashboard/constants.py
pipelines/rj_escritorio/rain_dashboard/schedules.py
models/clima_pluviometro/schema.yml
src/app/(demo)/sobre/sobre-content.tsx
```
