# Protocolo IoT Nautam

[![Language: EN](https://img.shields.io/badge/lang-EN-blue.svg)](README.md) | **PT**

Framework HALE + HPG: Endereçamento Harmônico e Grade de Protocolo para IoT

[![DOI: HPG 1.0](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.19056387-blue.svg)](https://doi.org/10.5281/zenodo.19056387)
[![DOI: HALE](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.18901934-blue.svg)](https://doi.org/10.5281/zenodo.18901934)
[![License: BSL 1.1](https://img.shields.io/badge/License-BSL_1.1-lightgrey.svg)](LICENSE)
[![Site](https://img.shields.io/badge/site-nautam--iot-blue.svg)](https://guilherme-machado-ceo.github.io/nautam-iot-protocol-site/)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](hale_core/)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B.svg)](dashboard.py)
[![Next.js 15](https://img.shields.io/badge/Sim_Web-Next.js_15-black.svg)](demo-web/harmonic-demo/)
[![Hubstry](https://img.shields.io/badge/by-Hubstry%20Deep%20Tech-0E8A7A.svg)](https://hubstry.dev)

> Uma abordagem harmônica de comunicação digital para dispositivos conectados,
> construída sobre a matemática do som.

## Visão geral

Nautam é uma tecnologia de comunicação digital para Internet das Coisas (IoT)
em pesquisa e desenvolvimento pela **Hubstry Deep Tech**. Seu framework HALE +
HPG investiga endereçamento harmônico e organização de canais derivados
matematicamente. Seu modelo usa relações racionais da série harmônica. O
repositório implementa mapeamento estático de canais e análise espectral; o
roteamento omnicanal entre meios físicos permanece no escopo de pesquisa.

O marco atual é uma **prova de conceito experimental digital no Nível de
Prontidão Tecnológica (Technology Readiness Level, TRL) 3**. As capacidades
demonstradas incluem o espaço de endereçamento harmônico, quadros digitais
coerentes, recepção em software e integração com fontes públicas qualificadas.
Os próximos gates de maturidade cobrem enquadramento completo, qualificação de
fontes, artefatos reproduzíveis e validação em canal físico. Conectividades
estabelecidas, como LoRaWAN e NB-IoT, permanecem referências técnicas para
estudos comparativos futuros.

## Base verificada

- **Maturidade:** TRL 3, sustentado por evidência digital reproduzível.
- **H16:** 159 razões irredutíveis conforme a definição retangular.
- **Omnigrid:** 318 endereços formados por H16 e duas polaridades.
- **HPM-D48:** 12 canais a 48 kHz, 480 amostras por quadro de 10 ms, frequência
  fundamental de 6 kHz, Modulação por Código de Pulso (Pulse-Code Modulation,
  PCM) de 16 bits, receptor Goertzel e diagnósticos por Transformada Rápida de
  Fourier (Fast Fourier Transform, FFT).
- **Canal:** emulado em software, com ruído sintético aplicado ao PCM digital.
  A evidência atual cobre o caminho digital; alcance de rádio, energia e
  interferência em campo pertencem à etapa de validação física.
- **Caminho físico:** a validação em canal físico está prevista como condição
  externa futura, sujeita a equipamento fornecido por receita, parceiro, edital
  ou cliente.

## Modelo matemático

O conjunto harmônico racional retangular é:

```text
H_N = { a/b ∈ Q⁺ : gcd(a, b) = 1, 1 ≤ a ≤ N, 1 ≤ b ≤ N }
```

Sua cardinalidade é:

```text
|H_N| = 2 · Σ φ(b) − 1, para b = 1 ... N
|H_16| = 159
```

A Omnigrid bidimensional adiciona polaridade:

```text
O_N = H_N × {-1, +1}
|O_16| = 159 × 2 = 318
```

Outras equações de sinal implementadas pelo código de pesquisa incluem:

```text
s(t) = Σ Aₖ sin(2π(aₖ/bₖ)f₀t + φₖ)
P(a/b) = 1 / (a + b)
T_sync = mmc(b₁, b₂, ...) / f₀
```

## Elo: enlace em áudio, por software

`nautam_elo/` leva uma leitura real de clima num quadro de áudio de 1,2 segundo
e a recupera com verificação de erro, em canal emulado. A versão 2 traz
sincronização mais forte, dados compactos e correção de erro, de onde vem o
ganho sobre a versão 1. Na recuperação da mensagem, a grade harmônica teve
desempenho semelhante ao de uma grade uniforme; seu papel no Nautam é o
**endereçamento com significado**, em que a posição na série identifica país,
lugar e sensor.

## Estado das aplicações

| Frente | Estado atual da evidência |
| --- | --- |
| Smart Air | Observações elegíveis do OpenAQ estão integradas. |
| Smart Energy | Dados públicos do ONS estão integrados. |
| Smart Mobility | Experimental, mergeada e opt-in; homologação pendente. |
| Qualificação SMTR | Qualificador somente leitura; aprovação pendente. |
| Smart Climate | Fontes em qualificação; nenhum resultado PASS. |
| Smart Water | Candidata; qualificação independente em paralelo. |
| Smart Coast | NOAA CO-OPS é candidata à qualificação DT-06. |

Smart Air usa hoje observações elegíveis do AirNow, nos Estados Unidos, via
OpenAQ. Smart Energy usa dados do Operador Nacional do Sistema Elétrico (ONS) do
Brasil. Smart Mobility é ativada somente por `LIVE_MOBILIDADE=1` e usa um quadro
lógico HPM-D48 separado sobre o canal emulado.

O adaptador, o qualificador somente leitura e o workflow da Secretaria Municipal
de Transportes do Rio de Janeiro (SMTR) estão implementados. A qualificação
operacional, a homologação e a aprovação do mapa de mobilidade continuam
pendentes. Smart Climate avança pela qualificação de fontes antes da integração.
No reteste em GitHub Codespaces, ambas as origens responderam. O CEMADEN
informou que o parâmetro de token não podia estar vazio; o INMET expôs o
inventário de estações, enquanto as requisições de observações não retornaram
dados sem token. Essas são observações operacionais do reteste, não a
confirmação de contratos oficiais de autenticação. Ambas as fontes permanecem em
HOLD técnico e jurídico enquanto a licença não for resolvida.

Smart Water e Smart Coast são candidatas independentes. Suas qualificações podem
avançar em paralelo dentro da capacidade disponível dos agentes, dos limites de
dependência, do isolamento de arquivos e dos gates científicos. No máximo uma
vertical pode permanecer em implementação ativa por vez. Uma vertical em HOLD
por dependência externa não ocupa essa vaga. NOAA CO-OPS é candidata à
qualificação de Smart Coast na NAUTAM-DT-06; nenhuma implementação está aprovada
antecipadamente.

## Interfaces e escopo

Esta matriz capacidade-interface separa a funcionalidade implementada da
evidência que cada superfície pode fornecer.

| Interface | Capacidade | Limite da evidência |
| --- | --- | --- |
| GitHub Pages | Site externo do projeto | Visão institucional do projeto. |
| Next.js / Vercel | Dados públicos reais | Leituras ONS e SMTR; digital. |
| Streamlit | Matemática e dados reais | Leituras ONS e SMTR; canal emulado. |
| Nautam Live | Dados públicos reais | Processamento por canal emulado. |
| Swagger `/docs` | Interface OpenAPI | Contrato da API num host configurado. |
| `nautam_kit` | Dispositivos virtuais, só software | Valores de exemplo; sem hardware. |
| Repositório científico | Trabalho relacionado | Escopo separado. |
| Zenodo | Registros citáveis com DOI | Revisão é um gate separado. |

Os alvos públicos documentados são o [site GitHub Pages][nautam-site] externo, a
[demo Next.js][vercel-demo] e o [dashboard Streamlit][streamlit-app]. Esses
links identificam as superfícies públicas documentadas; o estado atual de cada
deploy é mantido pelos respectivos hosts e pode ser verificado neles.

O dashboard Streamlit e a demo Next.js leem dados públicos do ONS (energia) e da
SMTR (ônibus do Rio) e não exibem valor substituto quando a fonte falha. O
Nautam Live grava e processa observações públicas reais e elegíveis
por processamento digital e um **canal emulado em software**. A
aplicação Fastify define o Nautam Live em `/live` e o Swagger/OpenAPI em `/docs`
num host configurado da API.

## Arquitetura

```text
iot-protocol-hubstry/
├── dashboard.py                  # Streamlit: matemática e dados públicos reais
├── demo-web/harmonic-demo/       # Demo Next.js com dados públicos reais
├── hale_core/                    # Pipeline de endereçamento HALE
├── hpg_core/                     # Grade HPG e processamento de sinal
├── server/src/live/              # Ingestão real e caminho HPM-D48
├── server/src/index.ts           # Fastify, Nautam Live e Swagger
├── nautam_kit/                   # Loja virtual: dispositivos, endereços e trilha
├── nautam_elo/                   # Enlace em áudio, por software (canal emulado)
├── security/                     # Autenticação de dispositivos (experimental)
└── docs/                         # Documentação em inglês e português
```

O caminho HPM-D48 gera e recebe quadros digitais e aplica um canal emulado de
Ruído Gaussiano Branco Aditivo (Additive White Gaussian Noise, AWGN). Os
caminhos Python, TypeScript, dashboard e web contribuem com evidências
complementares para a base digital TRL 3. A validação em canal físico é a próxima
etapa para medir rádio, energia, alcance e interferência em campo.

## Executar localmente

Clone o repositório uma vez:

```bash
git clone https://github.com/guilherme-machado-ceo/iot-protocol-hubstry.git
cd iot-protocol-hubstry
```

Execute o dashboard matemático Streamlit:

```bash
pip install -r requirements.txt
streamlit run dashboard.py
```

Abra `<http://localhost:8501>`. A seção de sinal lê dados públicos reais e
precisa de internet; o canal é emulado.

Execute a demo Next.js:

```bash
cd demo-web/harmonic-demo
npm install
npm run dev
```

Abra `<http://localhost:3000>`. Ela lê as fontes públicas diretamente e não
depende da API do Nautam Live.

## API e kit de dispositivos

A implementação da interface de programação de aplicações (Application
Programming Interface, API) usa Fastify. Em um host configurado, `/live`
apresenta o caminho Nautam Live e `/docs` apresenta a documentação
Swagger/OpenAPI. Os caminhos são mostrados como código, não como links
relativos, pois este README não define nem atesta um host público da API.

[`nautam_kit/`](nautam_kit/README.md) roda uma loja virtual com
`python3 -m nautam_kit`, sem instalar nada. Dispositivos virtuais se autenticam,
trocam mensagens e deixam uma trilha de auditoria, e cada endereço diz o papel e
a estação do dispositivo. Todos os valores são de exemplo.

## Referências científicas

Os registros Zenodo abaixo fornecem artefatos de pesquisa citáveis. Revisão
científica, reprodução independente e validação em canal físico são gates de
evidência separados. Cada registro mantém sua própria licença declarada e não
muda a licença do código-fonte deste repositório.

- **Harmonic Protocol Grid (HPG 1.0):**
  [10.5281/zenodo.19056387](https://doi.org/10.5281/zenodo.19056387)
- **HALE: Harmonic Addressing & Labeling Equation:**
  [10.5281/zenodo.18901934](https://doi.org/10.5281/zenodo.18901934)
- **Repositório científico relacionado:**
  [Hubstry HALE Ecosystem][hale-repository]

O repositório HALE é um trabalho externo relacionado. Ele não está incorporado
a este repositório e não é apresentado como prova de revisão por pares ou de
validação do protocolo.

## Roadmap de validação

Os gates ordenados de evidência digital são:

1. Manter H16 = 159, Omnigrid = 318 e as invariantes HPM-D48 sob testes
   automatizados.
2. Concluir enquadramento binário, sincronização, verificação de integridade e
   medição de erro de bits antes de mudar alegações de maturidade.
3. Publicar artefatos digitais verificáveis e sua proveniência quando atenderem
   à política de evidência do repositório.
4. Concluir qualificação operacional e homologação da SMTR antes de aprovar o
   mapa Smart Mobility.
5. Integrar Smart Climate somente após uma fonte passar por qualificação
   técnica, de licença, de proveniência e de dados ausentes.
6. Avançar qualificações independentes de Smart Water e Smart Coast dentro da
   política de paralelismo controlado. NOAA CO-OPS é candidata a Smart Coast na
   NAUTAM-DT-06; qualificação não pré-aprova implementação.

A validação em canal físico continua prevista como condição externa futura. Ela
ampliará a evidência digital atual com medições de rádio, energia, alcance e
interferência em campo quando houver equipamento fornecido por receita,
parceiro, edital ou cliente.

## Hubstry, autoria e repositórios relacionados

O **Nautam** é desenvolvido pela **Hubstry Deep Tech**, fundada em 2024 no
Brasil.

- **Autor e líder do projeto:** Guilherme Gonçalves Machado
- **ORCID:**
  [0009-0008-1083-0784](https://orcid.org/0009-0008-1083-0784)
- **Hubstry:** [hubstry.dev](https://hubstry.dev)
- **Este repositório:** [iot-protocol-hubstry][nautam-repository]
- **Repositório científico relacionado:**
  [hubstry-hale-ecosystem][hale-repository]

## Licença

O código-fonte está disponível sob a **Business Source License 1.1
(BSL 1.1, licença de código-fonte disponível)**. Veja [LICENSE](LICENSE).

- A licença permite leitura, cópia, modificação, redistribuição, uso fora de
  produção e pesquisa acadêmica, ensino ou avaliação pessoal sem fins
  comerciais.
- Qualquer outro uso em produção, incluindo serviço hospedado ou incorporação em
  produto, exige licença comercial. Contato:
  <guilhermemachado.ceo@hubstry.dev>.
- Cada versão muda para a Apache License 2.0 quatro anos após sua primeira
  publicação.
- Versões publicadas antes de 03/11/2026 permanecem sob a licença com que foram
  publicadas.

Copyright (c) 2024-2026 Guilherme Gonçalves Machado / Hubstry Deep Tech.

Os artefatos Zenodo mantêm suas próprias licenças; elas não mudam a licença BSL
1.1 do código-fonte deste repositório.

[hale-repository]: https://github.com/guilherme-machado-ceo/hubstry-hale-ecosystem
[nautam-repository]: https://github.com/guilherme-machado-ceo/iot-protocol-hubstry
[nautam-site]: https://guilherme-machado-ceo.github.io/nautam-iot-protocol-site/
[streamlit-app]: https://nautam-iot-protocol.streamlit.app/
[vercel-demo]: https://iot-protocol-hubstry.vercel.app/
