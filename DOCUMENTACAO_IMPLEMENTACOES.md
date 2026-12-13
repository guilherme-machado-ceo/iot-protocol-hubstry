# Inventário de implementações do Nautam

Este documento registra o que existe no repositório e o estágio de cada
capacidade. Código mergeado não implica ativação em produção. O Nautam permanece
uma prova de conceito digital em TRL 3 (Technology Readiness Level, nível de
maturidade tecnológica).

## 1. Núcleo matemático

### H16 e Omnigrid

- `server/src/protocol/h16.ts` e `hpg_core/omnigrid.py` implementam a definição
  retangular de H16: razões irredutíveis com `1 ≤ a, b ≤ 16`.
- H16 contém **159 razões**.
- Omnigrid é `H_N × {-1, +1}` e contém **318 endereços** para `N = 16`.
- Esses valores são endereços lógicos. Eles não demonstram 318 enlaces físicos
  simultâneos.

### HPM-D48

`server/src/live/protocolo.ts` implementa o perfil digital usado pelo Nautam
Live:

- taxa de amostragem de 48 kHz;
- 480 amostras por quadro, com duração de 10 ms;
- frequência fundamental `f0 = 6 kHz`;
- 12 canais em bins inteiros de 100 Hz;
- PCM de 16 bits;
- fases de Schroeder e escala fixa;
- receptor Goertzel nos canais conhecidos;
- decodificador FFT cego para contraste;
- canal emulado com ruído gaussiano branco aditivo.

Esse perfil não altera o HPM 1.0 histórico de `f0 = 16.384 Hz` usado por outras
demonstrações do repositório.

## 2. Nautam Live

A API Fastify em `server/` serve:

- painel público em `/live`;
- resposta pública em `/api/live/public`;
- documentação Swagger/OpenAPI em `/docs`.

O quadro principal combina dados reais publicados pelas fontes com uma forma de
onda e um canal gerados em software. A declaração técnica permanece:

> simulação de sinal com dados reais; energia e interferência em campo não
> medidas

### Smart Air

- Fonte: AirNow via OpenAQ.
- Parâmetros configurados: PM2,5, PM10, O3 e NO2.
- O adaptador exige monitor fixo e licença vigente que permita uso comercial e
  redistribuição.
- Nenhuma estação brasileira passou na qualificação registrada; por isso a
  amostra atual usa localizações dos Estados Unidos.

### Smart Energy

- Fonte: Operador Nacional do Sistema Elétrico (ONS).
- Séries: carga, geração hidráulica, eólica e solar do Sistema Interligado
  Nacional.
- O adaptador lê somente a cauda necessária do arquivo público e preserva
  unidade, instante, licença e atribuição.

### Smart Mobility

- Fonte: API beta da Secretaria Municipal de Transportes (SMTR), Rio de Janeiro.
- Estado: implementação experimental mergeada, isolada e opt-in.
- Mapa atual: `mob-483-v0`, com 12 veículos fixos da linha 483.
- O quadro de mobilidade é separado do quadro OpenAQ/ONS e reutiliza HPM-D48.
- Ausência ou leitura antiga deixa o canal vazio; velocidade observada igual a
  zero continua sendo valor válido.
- A ativação exige exatamente `LIVE_MOBILIDADE=1`. A presença do código não
  comprova que a variável esteja definida numa implantação.

A infraestrutura de qualificação longitudinal existe em
`.github/workflows/qualificacao-smtr.yml` e `deploy/live/qualificar_smtr.py`.
Ainda não há resultado final de sete dias versionado nem mapa `mob-483-v1`
homologado.

### Smart Climate

O reconhecimento do Alerta Rio e de fontes alternativas foi concluído, mas
nenhuma fonte recebeu `PASS`:

- CEMADEN e INMET: `HOLD` técnico e jurídico após reteste em GitHub
  Codespaces; as observações exigem token e nenhuma licença de dados aplicável
  foi localizada;
- NOAA MADIS: `HOLD` por restrições de distribuição e cobertura não confirmada;
- NOAA ISD: `FAIL` operacional e `HISTÓRICA`.

Não existem adaptador, mapa, fixture, quadro ou integração climática.

### Smart Water e Smart Coast

Permanecem no backlog. Não existem adaptadores, mapas, fixtures ou quadros
operacionais para essas verticais.

## 3. Interfaces

### Site institucional

O README aponta para o site GitHub Pages em repositório externo. Este repositório
não contém o workflow ou o conteúdo desse site e não comprova seu estado atual de
publicação.

### Simulador Next.js

`demo-web/harmonic-demo/` é uma simulação visual. Ele gera atividade e métricas
aleatórias e não executa H16, HPM-D48 nem consulta o Nautam Live. A hospedagem
Vercel é uma superfície externa; o workflow deste repositório valida o build,
não comprova o deploy.

### Dashboard Streamlit

`dashboard.py` executa funções matemáticas reais do HALE, HPG e módulos de
segurança sobre entradas e dados simulados. Ele não é o Nautam Live e não deve
ser descrito como telemetria física. A publicação documentada usa a branch
`master`, espelhada por fast-forward a partir de `main`.

### Swagger/OpenAPI

O servidor registra Swagger UI em `/docs`. Essa interface documenta a API; sua
existência no código não comprova que uma determinada implantação esteja ativa.

### SDK Raspberry Pi

`sdk/raspberry-pi/` é um protótipo incompleto. O pacote referencia módulos que
não existem no diretório e não possui uma suíte de testes que demonstre um SDK
importável ou integração HPM-D48. Nenhuma aquisição ou validação em hardware faz
parte da fase atual.

### Repositório científico e Zenodo

O framework HALE também é referenciado por um repositório científico externo.
Não existe sincronização automática ou dependência de pacote comprovada entre os
repositórios.

Os artefatos científicos estão publicados no Zenodo com DOI:

- HALE: [10.5281/zenodo.18901934](https://doi.org/10.5281/zenodo.18901934);
- HPG 1.0: [10.5281/zenodo.19056387](https://doi.org/10.5281/zenodo.19056387).

Zenodo e DOI tornam os artefatos citáveis. Este repositório não contém evidência
independente de revisão por pares.

## 4. Segurança

O repositório contém demonstrações e pesquisa em:

- HSL Challenge/Response;
- detecção por desvio de fase;
- rotação de chaves por LFSR;
- configuração C++ com Argon2id, JWT e AES-256-GCM;
- documentação de criptografia pós-quântica.

Não há integração comprovada de `liboqs`, Kyber ou Dilithium no código C++ atual.
Os métodos `pqcKeygen`, `pqcEncaps`, `pqcDecaps`, `pqcSign` e `pqcVerify` não
existem em `SecureConfig`. O simulador Next.js também não apresenta métricas
reais de PQC.

Esses itens devem ser tratados como pesquisa ou demonstração até que existam
implementação, testes e modelo de ameaça auditado.

## 5. Maturidade e validação

O estado declarado é TRL 3 para a camada digital. Estão demonstrados em
software:

- geração e recepção de quadros digitais;
- coerência dos canais no perfil HPM-D48;
- reconstrução em canal emulado;
- integração com fontes públicas de dados;
- evidências experimentais de mobilidade no domínio digital.

Permanecem na agenda:

- quadro binário completo e critérios de integridade;
- artefatos digitais públicos e verificáveis;
- ruído real com licença compatível;
- validação em canal físico;
- alcance, energia e interferência em campo;
- pilotos com parceiro que forneça a condição externa de hardware.

Esses itens não são pré-requisitos para reconhecer a prova de conceito digital,
mas são necessários antes de alegações de protocolo físico maduro ou TRL 4.

## 6. Licença e autoria

O código atual está sob Business Source License 1.1, conforme `LICENSE`. Os
artefatos científicos preservam suas próprias licenças CC BY 4.0 e não alteram a
licença do código.

Autor: Guilherme Gonçalves Machado — Hubstry Deep Tech.
