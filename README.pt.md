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

O projeto é uma **prova de conceito experimental digital no Nível de Prontidão
Tecnológica (Technology Readiness Level, TRL) 3**. Não é um protocolo físico
pronto para produção e não alega substituir conectividades estabelecidas, como
LoRaWAN ou NB-IoT. Código existente, funcionalidades mergeadas e URLs públicas
não comprovam por si só deploy atual, disponibilidade em produção, transmissão
física ou desempenho em campo.

## Base verificada

- **Maturidade:** TRL 3, sustentado por evidência digital reproduzível.
- **H16:** 159 razões irredutíveis conforme a definição retangular.
- **Omnigrid:** 318 endereços formados por H16 e duas polaridades.
- **HPM-D48:** 12 canais a 48 kHz, 480 amostras por quadro de 10 ms, frequência
  fundamental de 6 kHz, Modulação por Código de Pulso (Pulse-Code Modulation,
  PCM) de 16 bits, receptor Goertzel e diagnósticos por Transformada Rápida de
  Fourier (Fast Fourier Transform, FFT).
- **Canal:** emulado em software. O caminho atual adiciona ruído sintético ao
  PCM digital; não mede alcance de rádio, energia ou interferência em campo.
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

## Estado das aplicações

| Frente | Estado atual da evidência |
| --- | --- |
| Smart Air | Observações elegíveis do OpenAQ estão integradas. |
| Smart Energy | Dados públicos do ONS estão integrados. |
| Smart Mobility | Experimental, mergeada, desativada e opt-in. |
| Qualificação SMTR | Qualificador somente leitura; aprovação pendente. |
| Smart Climate | Fontes em qualificação; nenhum resultado PASS. |
| Smart Water | Backlog; nenhuma implementação alegada. |
| Smart Coast | Backlog; nenhuma implementação alegada. |

Smart Air usa hoje observações elegíveis do AirNow, nos Estados Unidos, via
OpenAQ. Smart Energy usa dados do Operador Nacional do Sistema Elétrico (ONS) do
Brasil. Smart Mobility é ativada somente por `LIVE_MOBILIDADE=1` e usa um quadro
lógico HPM-D48 separado sobre o canal emulado.

O adaptador, o qualificador somente leitura e o workflow da Secretaria Municipal
de Transportes do Rio de Janeiro (SMTR) estão implementados. A qualificação
operacional, a homologação e a aprovação do mapa de mobilidade continuam
pendentes. Smart Climate não pode ser integrada até uma fonte obter resultado
PASS documentado. Um reteste no GitHub Codespaces alcançou CEMADEN e INMET, mas
ambos permanecem em HOLD técnico e jurídico porque as observações exigem token e
nenhuma licença de dados aplicável foi localizada.

## Interfaces e escopo

Esta matriz capacidade-interface separa a funcionalidade implementada da
evidência que cada superfície pode fornecer.

| Interface | Capacidade | Limite da evidência |
| --- | --- | --- |
| GitHub Pages | Site externo do projeto | Não comprova execução do protocolo. |
| Next.js / Vercel | Simulação visual | Usa métricas e atividade simuladas. |
| Streamlit | Matemática real; dados simulados | Sem caminho físico. |
| Nautam Live | Dados públicos reais | Processa por canal emulado. |
| Swagger `/docs` | Interface OpenAPI | Somente no host da API. |
| SDK Raspberry Pi | Protótipo incompleto | Não é release de hardware. |
| Repositório científico | Trabalho externo relacionado | Escopo separado. |
| Zenodo | Registros citáveis com DOI | Sem alegação de peer review. |

Os alvos públicos documentados são o [site GitHub Pages][nautam-site] externo, a
[simulação Next.js][vercel-demo] e o [dashboard Streamlit][streamlit-app]. A
presença desses endereços neste README ou em configuração mergeada não afirma
que estejam atualmente implantados, acessíveis ou atualizados.

O dashboard Streamlit executa a matemática HALE/HPG e a implementação Python do
repositório, mas suas entradas e seus dados de aplicação são simulados. Ele não
deve ser descrito como "sem simulação". O Nautam Live processa observações reais
e elegíveis de fontes públicas com processamento digital real e um **canal
emulado em software**. A aplicação Fastify expõe o Nautam Live em `/live` e o
Swagger/OpenAPI em `/docs` no mesmo host da API; este documento não afirma uma
origem pública canônica para a API.

## Arquitetura

```text
iot-protocol-hubstry/
├── dashboard.py                  # Streamlit: matemática real, entradas simuladas
├── demo-web/harmonic-demo/       # Simulação visual Next.js
├── hale_core/                    # Pipeline de endereçamento HALE
├── hpg_core/                     # Grade HPG e processamento de sinal
├── server/src/live/              # Ingestão real e caminho HPM-D48
├── server/src/index.ts           # Fastify, Nautam Live e Swagger
├── sdk/raspberry-pi/             # Protótipo de software incompleto
├── security/                     # Componentes experimentais de segurança
└── docs/                         # Documentação em inglês e português
```

O caminho HPM-D48 gera e recebe quadros digitais e aplica um canal emulado de
Ruído Gaussiano Branco Aditivo (Additive White Gaussian Noise, AWGN). Os
caminhos C++, Python, TypeScript, dashboard e web têm níveis diferentes de
completude. Sua coexistência não eleva a tecnologia de comunicação acima do
TRL 3.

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

Abra `<http://localhost:8501>`. A implementação e os cálculos são reais; as
entradas e os dados de aplicação do dashboard são simulados.

Execute a simulação visual Next.js:

```bash
cd demo-web/harmonic-demo
npm install
npm run dev
```

Abra `<http://localhost:3000>`. Essa interface é uma simulação e não executa o
caminho de dados reais do Nautam Live.

## API e SDK

A implementação da interface de programação de aplicações (Application
Programming Interface, API) usa Fastify. Em um host configurado, `/live`
apresenta o caminho Nautam Live e `/docs` apresenta a documentação
Swagger/OpenAPI. Os caminhos são mostrados como código, não como links
relativos, pois este README não define nem atesta um host público da API.

O SDK Raspberry Pi em `sdk/raspberry-pi/` é um protótipo incompleto. Ele
referencia módulos de comunicação, sensores e utilidades que não estão
presentes. Ele não comprova pacote funcional, integração GPIO/I2C/SPI completa,
execução física ou release com suporte.

## Referências científicas

Os registros Zenodo abaixo fornecem artefatos de pesquisa citáveis. Um registro
com DOI não comprova revisão por pares, validação independente ou validação
física. Cada registro mantém a própria licença declarada e não muda a licença do
código-fonte deste repositório.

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
6. Manter Smart Water e Smart Coast no backlog até as frentes ativas atingirem
   seus gates de evidência.

A validação em canal físico continua prevista, mas somente como condição externa
futura. Até existirem medições, o projeto continuará classificando o canal como
emulado e não inferirá desempenho de rádio, energia, alcance ou interferência em
campo.

## Hubstry, autoria e repositórios relacionados

O **Nautam** é desenvolvido pela **Hubstry Deep Tech**, fundada em 2023 no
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
[vercel-demo]: https://hubstry-harmonic-protocol.vercel.app/
