# Nautam Live — mobilidade urbana experimental (NAUTAM-DT-02)

**PT** | [English](../en/nautam-live-mobility.md)

Este documento é a especificação curta da extensão. Ele vale para o código em
`server/src/live/smtr.ts`, `server/src/live/mobilidade.ts` e para a seção de
mobilidade de `server/src/live/config.ts`.

## 1. O que é e o que não é

- **É** um espelho digital operacional (_digital shadow_, cópia digital do
  estado observado) de uma linha de ônibus do Rio de Janeiro: velocidade
  observada de até 12 veículos, transmitida num quadro lógico HPM-D48 separado,
  por canal emulado.
- **É** a etapa experimental de um futuro gêmeo digital. Por isso não há modelo
  preditivo e não há atuação sobre os veículos.
- **Não é** transmissão por rádio, não mede energia e não se compara em
  eficiência com o MQTT (Message Queuing Telemetry Transport). Também não muda o
  TRL (Technology Readiness Level, nível de maturidade tecnológica).
- A declaração do painel continua a mesma: "simulação de sinal com dados reais;
  energia e interferência em campo não medidas".

## 2. Fonte

- **Endpoint:** `https://its.mobilidade.rio/v1/geolocalizacao/veiculos` (API
  Centralizada da SMTR, **beta**)
- **Substitui:** `https://dados.mobilidade.rio/gps/sppo` (descontinuado; HTTP
  404 em 13/12/2026)
- **Licença:** CC BY 4.0
- **Atribuição:** Secretaria Municipal de Transportes — SMTR, Prefeitura da
  Cidade do Rio de Janeiro — PCRJ
- **Ficha:** <https://www.data.rio/documents/bc16ed45dda5434999ed3e4e9dbee56f>
- **Chave:** Não exige
- **Limites do gateway:** 5 requisições/s; timeout de 15 a 30 s; até 60 s entre
  recepção e publicação
- **Ressalva da ficha:** A API é proxy dos fornecedores e a PCRJ não responde
  por exatidão; por ser beta, o formato pode mudar sem aviso

**Unidade da velocidade: inferida empiricamente, não documentada.** Em
13/12/2026 (linha 483, 358 pares) comparamos a velocidade informada com a
velocidade derivada das posições sucessivas. O resultado foi r ≈ 0,87–0,88 e
erro médio de cerca de 6 km/h, compatível com km/h. Essa incerteza é **da
fonte**, não do protocolo.

## 3. Adaptador (regras determinísticas)

1. **Consulta.** Um único minuto UTC por execução, com `sistema=sppo`,
   `servico=483` e `limit=5000`. A paginação segue `next_cursor` até 3 páginas.
   O limite HTTP (`SMTR_TIMEOUT_MS`) é de 1,5 s para a coleta inteira, com um
   único sinal de abortar para todas as páginas. A latência medida da SMTR ficou
   entre 0,11 e 0,85 s.
2. **Esquema.** A validação é estrita por registro, com Zod (biblioteca de
   validação de esquemas). Os campos lidos são `id_veiculo`, `fornecedor`,
   `servico`, `latitude`, `longitude`, `velocidade`, `datetime` e
   `datetime_servidor`. Campos extras são descartados sem leitura. Um registro
   inválido é rejeitado com motivo `esquema`. Se o envelope inteiro for
   inválido, falha só a coleta SMTR.
3. **Validade.** Cada registro passa pelas checagens abaixo, nesta ordem:
   - outra linha: rejeitado;
   - instante ilegível: rejeitado;
   - instante futuro (mais de 10 s à frente de `datetime_servidor` ou da
     coleta): rejeitado;
   - fora do município: rejeitado. O teste é um retângulo com cerca de 1 km de
     folga, feito só em memória;
   - velocidade nula, não finita ou negativa: rejeitado.
4. **Deduplicação.** Cada `id_veiculo` gera no máximo uma leitura. Vence o
   registro com o `datetime` mais recente. No mesmo instante, a ordem de
   desempate é total:
   1. fornecedor em ordem alfabética;
   2. menor velocidade;
   3. `datetime_servidor` mais antigo, com nulo por último.

   Registros que empatam nos três critérios produzem a mesma leitura. Isso cobre
   o empate residual (mesmo veículo, mesmo fornecedor e mesmo instante, com
   valores diferentes). A regra é uma convenção para o resultado não depender da
   ordem de chegada; **não indica qual registro é fisicamente mais exato**. Um
   teste confirma que as 120 ordens possíveis de 5 registros dão a mesma saída.
   As fixtures reais não têm nenhum empate residual.

5. **Divergência.** Quando há mais de um registro no mesmo instante, do mesmo
   fornecedor ou de fornecedores diferentes, a leitura guarda o |Δv| máximo e o
   número de registros (`registrosNoInstante`), e a execução contabiliza a
   divergência se |Δv| > 0. Os valores não são combinados nem calculados por
   média.
6. **Isolamento.** O adaptador nunca lança exceção: qualquer falha vira
   `{ ok: false, erro }`. A mensagem de erro não inclui o corpo da resposta,
   porque ele traria coordenadas.

## 4. Temporalidade (M04)

- **Métrica:** Latência da fonte
  - **Definição:** `datetime_servidor − datetime`
  - **Onde aparece:** `latenciaFonteS` (quadro)
- **Métrica:** Idade na ingestão
  - **Definição:** instante real da coleta − `datetime`
  - **Onde aparece:** `idadeIngestaoS` (quadro)
- **Métrica:** Idade na apresentação
  - **Definição:** agora − `datetime`
  - **Onde aparece:** `idadeApresentacaoS` (endpoint) e coluna "Idade agora"
    (calculada no navegador)

- **Janela consultada:** o minuto [agora − 2 min, agora − 1 min). A API filtra
  pelo minuto de chegada ao servidor e publica até 60 s depois da recepção. O
  minuto corrente vem incompleto: medimos 6 registros, contra cerca de 90 nos
  minutos fechados.
- **Defasagem deliberada:** 2 minutos, que garantem que o minuto consultado
  fechou há pelo menos 60 s.
- **Limiar de obsolescência:** 240 s de idade na ingestão.
  - Uma leitura fresca chega com 60 a 120 s de idade (idade do minuto) mais a
    latência da fonte, cujo p95 medido foi de 51 s.
  - Acima de 240 s, o canal fica marcado como `antigo` e não entra no quadro. O
    máximo medido foi de 609 s.
  - A classificação usa o instante do veículo, nunca só o minuto consultado.
- **Registros futuros:** tolerância de 10 s. O maior adiantamento medido no
  relógio do AVL (Automatic Vehicle Location, localização automática de
  veículos) foi de 8 s.
- **Scheduler de 5 minutos:** cada execução consulta 1 dos 5 minutos do
  intervalo. A velocidade é uma amostra pontual por slot, não uma média do
  intervalo. Na fonte, a cadência por veículo e fornecedor é de cerca de 30 s
  (mediana medida). No painel, a cadência efetiva é de 5 minutos. **O painel não
  usa "tempo real".**

## 5. Quadro lógico experimental

- **Motor:** é o motor HPM-D48 existente, sem alteração: 48 kHz, 480 amostras,
  f0 de 6 kHz, 12 canais, PCM (Pulse-Code Modulation, modulação por código de
  pulso) de 16 bits, `ESCALA_PCM`, canal AWGN (Additive White Gaussian Noise,
  ruído gaussiano branco aditivo) a 20 dB e receptor Goertzel. H16 = 159 e
  Omnigrid = 318 continuam iguais. Não há multiplexação, canal novo ou perfil
  novo.
- **Mapa `mob-483-v0`** (experimental, não homologado):
  - canal i ↔ `MAPA_MOBILIDADE.veiculos[i]`, com 12 IDs fixos em ordem
    crescente;
  - um veículo ausente deixa o canal vazio e não desloca os demais;
  - nada é atribuído em tempo de execução;
  - trocar a frota exige versão nova por PR.
- **Seleção do mapa:** 10 coletas de 1 minuto, em 13/12/2026, das 14:25 às 14:35
  UTC (domingo). A regra é: mais minutos com observação atual, empate por id.
  Foram vistos 21 veículos e os 12 escolhidos apareceram nas 10 coletas. Como
  houve muitos empates, a escolha entre veículos sempre presentes acabou
  decidida pelo id. **Isso não é qualificação longitudinal** (ver seção 8).
- **Normalização `velocidade@v1`:**
  - `a = 0,1 + 0,9 × clamp(v/100, 0, 1)`; a faixa é de 0 a 100 km/h (unidade
    inferida);
  - veículo parado gera a = 0,10, acima do limiar de presença de 0,05; veículo
    ausente não gera tom. O painel nunca mostra ausente como zero;
  - acima de 100 km/h, o canal satura, recebe a marca `saturado` e é transmitido
    com a = 1;
  - inversa: `v̂ = 100 × clamp((â − 0,1)/0,9, 0, 1)`.
- **Erros reportados por canal:**
  - `erroProtocolo = |v̂ − clamp(v, 0, 100)|` mede a reconstrução;
  - `erroTotal = |v̂ − v|` inclui a saturação.
- **Reprodutibilidade:** a semente é
  `sementeDe("mobilidade:" + versão do mapa + ":" + slot)`, diferente da semente
  do quadro OpenAQ/ONS. O SHA-256 do PCM transmitido fica registrado em
  `quadro.hashPcmSha256`.

## 6. Derivação do erro de reconstrução (M01)

São três escalas, para N = 480 e SNR (Signal-to-Noise Ratio, relação
sinal-ruído) de 20 dB (fator 100), com 12 tons de amplitude 0,55:

1. **Amplitude original.** A potência agregada é P = Σ aᵢ²/2 = 12 × 0,55²/2 =
   1,815. O ruído tem variância σ² = P/100 = 0,01815, logo σ = 0,1347.
2. **PCM normalizada.** O quadro é multiplicado por `ESCALA_PCM` = 10^(−1/20)/12
   ≈ 0,07427, e o ruído é somado nessa escala: σ_PCM = 0,1347 × 0,07427 ≈
   0,0100.
3. **Amplitude recuperada.** O receptor aplica o ganho inverso â =
   2|X[k]|/(N·ESCALA_PCM). A componente do ruído em fase com o tom tem desvio
   σ_PCM·√(N/2) em X[k], e daí σ_a = σ_PCM·√(2/N)/ESCALA_PCM ≈ 0,0087.

Em velocidade, o ganho é 100/0,9 ≈ 111 km/h por unidade de amplitude:

- MAE (Mean Absolute Error, erro absoluto médio) teórico = 111 × σ_a × √(2/π) ≈
  **0,77 km/h**;
- p99 teórico ≈ 111 × 2,576 σ_a ≈ 2,5 km/h.

**Consequências e limites do modelo:**

- O ruído é calibrado pela potência do quadro inteiro. O erro absoluto de cada
  canal depende, portanto, da soma das amplitudes, e não da amplitude do próprio
  canal. Quadros com muitos ônibus parados (a = 0,10) têm erro menor, e canais
  de valor baixo têm erro relativo maior.
- O valor de 0,77 km/h é uma hipótese analítica, condicionada a AWGN, amplitudes
  iguais a 0,55, 12 canais ocupados e aproximação de SNR alta. A verificação
  experimental está na seção 7.
- Saturação: além de 100 km/h, o erro total cresce sem limite e é reportado à
  parte.
- Clipping: o PCM transmitido não sofre clipping por construção, porque o pico
  fica em −1 dBFS com os 12 canais no máximo. O clipping no receptor, após o
  ruído, é medido em `clippingRx`.
- Canais ausentes: entram no recall e na precisão, mas não no MAE.

## 7. Evidências da implementação (13/12/2026)

- **Medida:** σ_a, vetor sintético 12 × 0,55, 2.000 quadros
  - **Natureza:** Sintético + canal emulado
  - **Resultado:** 0,008724 (teórico 0,008696)
  - **Meta:** ±10%
  - **Classificação:** PASS
- **Medida:** MAE de velocidade, mesmo vetor
  - **Natureza:** Sintético + canal emulado
  - **Resultado:** 0,7745 km/h (teórico 0,7710)
  - **Meta:** ±10%
  - **Classificação:** PASS
- **Medida:** Recall, 3 fixtures reais × 200 realizações = 600 quadros
  - **Natureza:** Real + canal emulado
  - **Resultado:** 1,000 (7.200 de 7.200)
  - **Meta:** ≥ 99%
  - **Classificação:** PASS
- **Medida:** Precisão, idem
  - **Natureza:** Real + canal emulado
  - **Resultado:** 1,000 (0 falsos)
  - **Meta:** ≥ 99%
  - **Classificação:** PASS
- **Medida:** MAE de amplitude, idem
  - **Natureza:** Real + canal emulado
  - **Resultado:** 0,00414
  - **Meta:** ≤ 0,01
  - **Classificação:** PASS
- **Medida:** MAE de velocidade, idem
  - **Natureza:** Real + canal emulado
  - **Resultado:** 0,383 km/h (unidade inferida)
  - **Meta:** ≤ 1 km/h
  - **Classificação:** PASS
- **Medida:** p99 do erro de velocidade, idem
  - **Natureza:** Real + canal emulado
  - **Resultado:** 1,485 km/h (máximo 2,17)
  - **Meta:** ≤ 3 km/h
  - **Classificação:** PASS
- **Medida:** Clipping de transmissão, idem
  - **Natureza:** Digital
  - **Resultado:** 0
  - **Meta:** 0
  - **Classificação:** PASS
- **Medida:** Latência do quadro, p95 (Codespaces)
  - **Natureza:** Digital
  - **Resultado:** 6,9 ms (p50 4,0; máximo 15,1)
  - **Meta:** ≤ 20 ms
  - **Classificação:** PASS
- **Medida:** Integridade (SHA-256 do PCM)
  - **Natureza:** Digital
  - **Resultado:** 1 hash por conjunto de leituras; idêntico entre execuções
  - **Meta:** Reprodutível
  - **Classificação:** PASS
- **Medida:** Duração incremental do job (teste automatizado; job com mobilidade
  menos job sem, máximo de 3 repetições)
  - **Natureza:** Digital, com fontes simuladas
  - **Resultado:** SMTR ok: +20 ms; indisponível: +16 ms; lenta (esgota o
    timeout HTTP de 1,5 s): +1.550 ms
  - **Meta:** < 2 s nos três casos
  - **Classificação:** PASS
- **Medida:** Duração do job com fontes reais (local, antes do R01)
  - **Natureza:** Digital + fontes reais
  - **Resultado:** Mediana de 727 a 874 ms com mobilidade, contra 700 a 977 ms
    sem
  - **Meta:** Referência
  - **Classificação:** —
- **Medida:** Cobertura e estabilidade longitudinal
  - **Natureza:** Real
  - **Resultado:** Não medidas
  - **Meta:** Mediana ≥ 8 de 12 canais em 7 dias
  - **Classificação:** PENDING

**Ocupação controlada (R03).** Vetores sintéticos determinísticos, separados do
experimento com fixtures reais, com 40 quadros por padrão a 20 dB. As posições
dos canais e as velocidades são fixas, incluindo 0 km/h (amplitude no piso).

- **Canais ocupados:** 1
  - **VP:** 40
  - **FP:** 0
  - **FN:** 0
  - **Recall:** 100%
  - **Precisão:** 100%
  - **MAE (km/h):** 0,19
  - **Máximo (km/h):** 0,48
- **Canais ocupados:** 3
  - **VP:** 120
  - **FP:** 0
  - **FN:** 0
  - **Recall:** 100%
  - **Precisão:** 100%
  - **MAE (km/h):** 0,31
  - **Máximo (km/h):** 1,37
- **Canais ocupados:** 6
  - **VP:** 240
  - **FP:** 0
  - **FN:** 0
  - **Recall:** 100%
  - **Precisão:** 100%
  - **MAE (km/h):** 0,48
  - **Máximo (km/h):** 1,71
- **Canais ocupados:** 9
  - **VP:** 360
  - **FP:** 0
  - **FN:** 0
  - **Recall:** 100%
  - **Precisão:** 100%
  - **MAE (km/h):** 0,61
  - **Máximo (km/h):** 2,98
- **Canais ocupados:** 12
  - **VP:** 480
  - **FP:** 0
  - **FN:** 0
  - **Recall:** 100%
  - **Precisão:** 100%
  - **MAE (km/h):** 0,70
  - **Máximo (km/h):** 3,18

VP são os verdadeiros positivos, FP os falsos positivos e FN os falsos
negativos. Canal ausente nunca gerou detecção nem valor reconstruído. O erro
cresce com a ocupação porque o ruído é calibrado pela potência do quadro inteiro
(seção 6). Com 12 canais, que incluem 85 e 100 km/h, o erro máximo isolado
passou de 3 km/h. A meta de p99 ≤ 3 km/h foi definida para as fixtures reais e
lá é atendida (1,49 km/h), mas o resultado indica que linhas mais rápidas podem
chegar perto desse limite.

O MAE real (0,38 km/h) ficou abaixo do teórico (0,77 km/h) porque a velocidade
mediana da linha é baixa (amplitudes perto de 0,1 a 0,3), o que reduz a potência
do quadro e, com ela, o ruído absoluto. Isso é coerente com a seção 6 e **não**
permite generalizar para linhas mais rápidas.

## 8. Qualificação longitudinal (M07; protocolo NAUTAM-DT-03)

**Coleta em blocos (dezembro de 2026).** Na primeira rodada (T0 =
`2026-12-15T12:00:00Z`), o agendador do GitHub Actions entregou 29 das 672
coletas nominais. O método passou a ser este:

- Cada execução cobre **22 slots de 15 minutos** (5h30). O slot é o horário da
  grade (`slotNominalOrigem: grade_de_15_min`), e não mais uma estimativa.
- Leitura não utilizável é repetida uma vez, 60 segundos depois. As duas
  tentativas ficam gravadas; nada é preenchido.
- Cada coleta grava URL, ficha, licença, atribuição e o SHA-256 da resposta.
- Sem T0, ou fora de [T0, T0+168h), a execução não lê a fonte.
- Slot, horário real e minuto consultado precisam cair na mesma janela, inclusive
  na repetição. A análise descarta leituras fora dela (`leiturasForaDaJanela`).

**Operação, em Actions → "Qualificação SMTR (só leitura)" → Run workflow:**

1. Definir a variável `QUALIFICACAO_SMTR_T0` com uma hora cheia UTC futura.
2. Rodar com `acao=coletar` logo antes de T0. A projeção reproduzível
   (`python3 -I deploy/live/projetar_cobertura.py`), com as partidas reais da
   primeira rodada, dá 67,0% na seleção só com o agendador e 96,9% com nove
   partidas manuais. O mínimo é acima de 90%.
3. A frota é congelada sozinha na primeira partida agendada depois de T0+78h (72
   h mais 6 h para os últimos artefatos). Depois de T0+168h, `acao=avaliar` usa
   só esse mapa, com SHA-256 conferido.
4. Para parar antes, apagar a variável e cancelar a execução em andamento.

Os critérios de aceite da seção 8.4 não mudaram. As regras de cron das seções 8.1,
8.2 e 8.5 descrevem a primeira rodada. Slots de `acao=coletar` contam na amostra;
os de `acao=amostra` não contam.

**Opção prioritária:** o workflow `.github/workflows/qualificacao-smtr.yml`.

- Faz só leitura, não usa segredos, não faz deploy e não toca na AWS (Amazon Web
  Services) nem no GCP (Google Cloud Platform). A permissão é só
  `contents: read`.
- Cada execução que coleta grava um resumo agregado e sem coordenadas como
  artefato, com retenção de 30 dias.
- **O cron está ativo** (`7,22,37,52 * * * *`, nominal de 15 minutos), mas só
  coleta dentro da janela de 7 dias descrita abaixo.

### 8.1 Protocolo temporal

- **T0:** hora cheia UTC (Tempo Universal Coordenado), definida pelo fundador
  **depois** da primeira execução agendada, na variável de repositório
  `QUALIFICACAO_SMTR_T0` (não é segredo). Exemplo: a primeira execução agendada
  roda às 15:2x UTC; T0 = `2026-12-13T16:00:00Z` ou a meia-noite UTC seguinte.
- **T0 é imutável.** Cada artefato grava o T0 vigente; execuções com outro T0
  são descartadas da análise (`outroT0`). Mudar T0 reinicia o protocolo.
- **Janelas sem sobreposição:** seleção = [T0, T0+72h); validação =
  [T0+72h, T0+168h).
- **Limite temporal:** sem T0, antes de T0 ou a partir de T0+168h, a execução
  agendada termina **sem coletar e sem artefato**. O motivo aparece no resumo
  do job: `t0_nao_definido`, `t0_invalido`, `antes_de_t0` ou
  `qualificacao_encerrada`. Não há coleta indefinida.
- **Expectativa nominal (não garantida):** 96 execuções por dia; 288 slots na
  seleção; 384 na validação; 672 em 7 dias.

### 8.2 Rastreabilidade de cada execução (`execucao.json`)

- `inicio`: instante UTC capturado no primeiro passo do job, **antes** da
  coleta.
- `slotNominal`: **estimativa** do horário do cron a que a execução pertence.
  É o slot mais recente (minuto 7, 22, 37 ou 52) não posterior ao `inicio`. O
  campo `slotNominalOrigem` vale `estimativa_pelo_inicio`.
- `atrasoEstimadoS`: `inicio − slotNominal`. É o atraso do início do job em
  relação ao slot estimado, **não** a medição exata do atraso do scheduler.
- `instantesColeta`: `coletadoEm` de cada minuto consultado.
- `termino`: instante UTC depois da coleta, antes do envio do artefato.
- `evento`, `tentativa`, `runId`, `cron`, `t0` e `janela`: origem da execução
  (agendada ou manual), nova tentativa, T0 vigente e janela.

**Limitação da atribuição temporal:** o GitHub não informa o horário nominal de
cada execução, e o método não usa permissões nem infraestrutura adicionais.
Atrasos acima de 15 minutos **não são identificáveis inequivocamente**: a
execução cai no slot seguinte, que passa a parecer pontual, e o slot original
aparece como ausente (ou o seguinte como duplicata). As métricas de atraso são
estimativas e devem ser lidas assim.

### 8.3 Qualidade da coleta e cobertura

Cada coleta recebe uma única classificação, nesta ordem:

1. **API indisponível** (`indisponiveis`): erro de rede, timeout ou HTTP de
   erro.
2. **Resposta inválida** (`respostasInvalidas`): envelope sem lista `data`,
   `next_cursor` inválido ou JSON ilegível.
3. **Paginação incompleta** (`paginacaoIncompleta`): ainda havia
   `next_cursor` depois do limite de 3 páginas.
4. **Ausência de veículos** (`semVeiculos`): resposta vazia ou nenhum registro
   válido depois das regras do adaptador.
5. **Ausência de telemetria atual** (`semTelemetriaAtual`): há veículos, mas
   todos com idade acima de 240 s.
6. **Utilizável**: nenhum dos casos acima. Só essas coletas entram na seleção e
   na validação.

Na análise, por janela:

- **Slot coberto:** a primeira execução agendada, tentativa 1, com o T0
  vigente.
- **Ausente:** slot nominal sem execução coberta.
- **Slot com dado:** slot coberto com coleta utilizável. Ausentes e as cinco
  classes acima são contados separadamente e somados como "sem dado".
- **Atrasada (estimada):** slot coberto com `atrasoEstimadoS` acima de 300 s.
- **Não contam como slot:** execuções manuais (`workflow_dispatch`, como o
  smoke test), novas tentativas (`run_attempt > 1`), duplicatas no mesmo slot e
  execuções com outro T0. Elas são só contadas.

### 8.4 Seleção, congelamento e validação

1. **Baixar os artefatos** no Codespaces, depois de T0+72h para a seleção e de
   T0+168h para a validação:

   ```bash
   R=guilherme-machado-ceo/iot-protocol-hubstry
   mkdir -p artefatos
   gh run list -R "$R" -w qualificacao-smtr.yml -L 1000 \
     --json databaseId,conclusion \
     -q '.[] | select(.conclusion=="success") | .databaseId' |
     while read -r id; do
       gh run download "$id" -R "$R" -D "artefatos/$id" 2>/dev/null || true
     done
   ```

   Execuções sem artefato (as que não coletaram) são ignoradas.

2. **Seleção (só a primeira janela):**

   ```bash
   python3 -I deploy/live/qualificar_smtr.py selecionar \
     --entrada artefatos --t0 <T0> --saida selecao.json
   ```

   Recusa rodar antes de T0+72h, lê só slots da seleção e **nunca sobrescreve**
   `selecao.json`. O arquivo traz o mapa, o `mapaSha256`, a cobertura da janela
   e `frotaHomologavel`. Registre o `mapaSha256` (por exemplo, num comentário
   de PR) antes de validar.

3. **Validação (só a segunda janela):**

   ```bash
   python3 -I deploy/live/qualificar_smtr.py validar \
     --entrada artefatos --selecao selecao.json
   ```

   Lê o mapa congelado, confere o hash e não altera a seleção. Antes de
   T0+168h, o resultado é `PARCIAL`.

4. **Critérios de aceite** (todos obrigatórios para `PASS`):
   - **frota:** exatamente 12 identidades distintas no mapa congelado;
   - **cobertura da validação:** slots sem dado (ausentes, indisponíveis,
     respostas inválidas, paginação incompleta, sem veículos e sem telemetria
     atual) abaixo de 10% dos 384 nominais;
   - **cobertura da seleção:** a mesma regra sobre os 288 nominais;
   - **canais:** mediana de pelo menos 8 dos 12 canais com observação atual nas
     coletas das 6h às 22h (horário de Brasília) da validação;
   - **frescor:** p95 da idade na ingestão das observações dos 12 veículos do
     mapa, na validação, de no máximo 240 s.
   - **Linha 483 exclusiva:** não é verificável por esta coleta (a consulta já
     filtra `servico=483`); o relatório marca `ok: null` e o critério não
     entra no resultado.

5. **Resultado:** `PASS` só se todos os critérios obrigatórios forem atendidos.
   Se alguma métrica obrigatória estiver ausente, o resultado é `INCONCLUSIVO`,
   nunca `PASS`. Se algum critério falhar, `FAIL`, com evidência. Com `PASS`, o
   mapa `mob-483-v1` é criado por PR próprio.

**Limite de frescor (provisório).** A meta preliminar de 120 s para o p95 da
idade foi revista. Ela é incompatível com a defasagem deliberada da coleta
(seção 4): o minuto consultado já tem 60 a 120 s de idade quando é lido, e a
latência da fonte soma um p95 medido de 51 s. O limite adotado é 240 s, o mesmo
limiar de obsolescência do adaptador SMTR. Ele deve ser revisto com os dados da
validação.

### 8.5 Verificação da primeira execução agendada

1. Em Actions → "Qualificação SMTR (só leitura)", a primeira execução com
   evento `schedule` aparece em até cerca de 15 a 30 minutos depois do merge.
2. Sem `QUALIFICACAO_SMTR_T0`, ela termina com sucesso, sem artefato, e o
   resumo mostra `coletar=false` e `motivo=t0_nao_definido`. Isso prova que o
   cron está ativo.
3. Defina T0 (hora cheia UTC posterior a essa execução):

   ```bash
   gh variable set QUALIFICACAO_SMTR_T0 \
     -R guilherme-machado-ceo/iot-protocol-hubstry --body 2026-12-14T00:00:00Z
   ```

4. A primeira execução a partir de T0 deve mostrar `janela=selecao` e gerar o
   artefato `qualificacao-smtr-<run>-1`, com `execucao.json` (`slotNominal`,
   `inicio`, `instantesColeta` e `termino`) e um `coleta-*.json` sem
   coordenadas.

### 8.6 Desativação definitiva

Depois de T0+168h, as execuções agendadas já não coletam, mas continuam
disparando a cada 15 minutos. Para encerrar:

1. **Imediato:**
   `gh workflow disable qualificacao-smtr.yml -R guilherme-machado-ceo/iot-protocol-hubstry`.
2. **Definitivo:** PR que remove (ou comenta) o bloco `schedule` do workflow.
3. **Opcional:** apagar a variável `QUALIFICACAO_SMTR_T0`
   (`gh variable delete`). Sem T0, nenhuma execução agendada coleta.

O workflow não tem permissão de escrita nem automação para alterar a si
próprio; a desativação é sempre humana.

**Limitações do GitHub Actions:**

- Agendamentos podem atrasar ou ser descartados em horário de pico.
- Workflows agendados em repositórios públicos são desativados após 60 dias sem
  atividade.
- A frequência nominal (15 min) não é a efetiva; `selecionar` e `validar`
  medem a efetiva.
- Os runners padrão são gratuitos em repositório público, nas condições
  vigentes do GitHub.

**Comparação com o Scheduler da AWS:**

- **Critério:** Custo incremental
  - **GitHub Actions (prioritário):** US$ 0 na AWS
  - **Scheduler existente (job `nautam-live`):** Cerca de US$ 0 (já roda a cada
    5 min)
- **Critério:** Seleção de frota
  - **GitHub Actions (prioritário):** Sim: vê todos os veículos da linha (só IDs
    e idades)
  - **Scheduler existente (job `nautam-live`):** Não: por minimização, grava só
    os 12 do mapa e a contagem da linha
- **Critério:** Validação do mapa
  - **GitHub Actions (prioritário):** Sim
  - **Scheduler existente (job `nautam-live`):** Sim, depois do deploy (presença
    e idade por canal em `mobilityFrame`)
- **Critério:** Depende de deploy
  - **GitHub Actions (prioritário):** Não
  - **Scheduler existente (job `nautam-live`):** Sim, e de `LIVE_MOBILIDADE=1`
    (decisão do fundador)
- **Critério:** Risco operacional
  - **GitHub Actions (prioritário):** Nenhum na produção
  - **Scheduler existente (job `nautam-live`):** Nenhum para OpenAQ/ONS
    (isolado); só leitura extra na fonte

## 9. Persistência, minimização e retenção

- **Observações:** ficam em `LiveObservation`, com `provider = 'smtr'`,
  `stationRef = id_veiculo`, `sensorRef = smtr:<id>:velocidade` e `unit = km/h`.
  São gravados **só os 12 veículos do mapa**.
- **Quadro:** fica em `LiveRun.mobilityFrame`, uma coluna JSONB anulável criada
  pela migration aditiva `20261213150000_live_mobilidade`.
- **Contagem de observações novas:** `newObservations` continua contando só
  OpenAQ/ONS. O status do run e os indicadores de saúde não dependem da SMTR.
- **Coordenadas:** são usadas só em memória, para a checagem de município. Não
  são persistidas, não vão para log, não aparecem no endpoint nem no painel, e o
  painel não tem mapa. Os testes conferem isso.
- **Fixtures:** coordenadas truncadas para 3 casas (ver
  `server/tests/fixtures/smtr/README.md`), decisão tomada independentemente de a
  licença permitir redistribuição.
- **Retenção de 30 dias:** roda dentro do job, uma vez por hora (slot cheio).
  Apaga `LiveObservation` com `provider = 'smtr'` e anula
  `LiveRun.mobilityFrame` de slots com mais de 30 dias. Não toca em OpenAQ, ONS
  nem nas demais colunas de `LiveRun`. Foi testada num PostgreSQL isolado (CI e
  banco local descartável).
  - **R05:** começa junto com a coleta e **não depende da flag nem do sucesso da
    SMTR**. Roda com a mobilidade desligada, para expurgar dados de quando ela
    esteve ligada, e com a fonte fora do ar ou lenta.
  - Um erro da retenção fica em `retencaoMobilidade` no resumo do job e não muda
    o status do run.
- **Ativação (opt-in, R02):** só `LIVE_MOBILIDADE=1` ativa a mobilidade. Sem a
  variável, com `0` ou com qualquer outro valor, ela fica desativada: o job não
  consulta a SMTR e não grava `mobilityFrame`. A task definition de produção não
  define a variável, então **depois de um deploy a extensão fica desligada** até
  que você a ative por decisão própria.

## 10. Custo incremental mensal (AWS)

- **ECS Fargate (0,25 vCPU, 0,5 GB):** A SMTR corre em paralelo; +0,02 s típico
  e no máximo +1,55 s (fonte lenta) por execução × 288 por dia, cerca de 0,4 a
  1,5 h-tarefa por mês: menos de US$ 0,05
- **Tráfego de entrada:** Cerca de 55 KB por execução sem compressão,
  aproximadamente 0,5 GB por mês; entrada não é cobrada: US$ 0
- **RDS (armazenamento):** Cerca de 104 mil linhas (aproximadamente 50 MB) mais
  8.640 quadros × 3,3 KB (aproximadamente 28 MB) em 30 dias, dentro do volume já
  alocado: US$ 0
- **CloudWatch Logs:** Cerca de 200 bytes a mais por execução: menos de US$ 0,01
- **GitHub Actions (qualificação):** Fora da AWS; gratuito em repositório
  público
- **Total:** **Menos de US$ 0,10 por mês** (referência: menos de US$ 10)
