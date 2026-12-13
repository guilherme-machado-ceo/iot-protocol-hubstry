# Nautam IoT Protocol

HALE + HPG Framework: Harmonic Addressing and Protocol Grid for IoT

[![DOI: HPG 1.0](https://img.shields.io/badge/DOI-10.5281/zenodo.19056387-blue.svg)](https://doi.org/10.5281/zenodo.19056387)
[![DOI: HALE](https://img.shields.io/badge/DOI-10.5281/zenodo.18901934-blue.svg)](https://doi.org/10.5281/zenodo.18901934)
[![License: BSL 1.1](https://img.shields.io/badge/License-BSL_1.1-lightgrey.svg)](LICENSE)
[![Site](https://img.shields.io/badge/site-nautam--iot-blue.svg)](https://guilherme-machado-ceo.github.io/nautam-iot-protocol-site/)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](hale_core/)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B.svg)](dashboard.py)
[![Next.js 15](https://img.shields.io/badge/Sim_Web-Next.js_15-black.svg)](demo-web/harmonic-demo/)
[![Hubstry](https://img.shields.io/badge/by-Hubstry%20Deep%20Tech-0E8A7A.svg)](https://hubstry.dev)

> _A harmonic approach to digital communication for connected devices — built on
> the mathematics of sound._
>
> _Uma abordagem harmônica de comunicação digital para dispositivos conectados —
> construída sobre a matemática do som._

---

## Incrementos / Latest Implementations | [PT-BR]

- **Module:** **HALE Pipeline**
  - **Arquivo / File:** `hale_core/hale_equation.py`
  - **Descrição / Description:** Pipeline: f0 → H → h → ψ → c → M → g
- **Module:** **Funções ψ1-ψ4**
  - **Arquivo / File:** `hale_core/psi_functions.py`
  - **Descrição / Description:** 4 funções de endereçamento selecionáveis
- **Module:** **Omnigrid 2D**
  - **Arquivo / File:** `hpg_core/omnigrid.py`
  - **Descrição / Description:** Grade O_N = H_N × {-1, +1} com Euler
- **Module:** **HPM 1.0**
  - **Arquivo / File:** `hpg_core/hpm_config.py`
  - **Descrição / Description:** 12 canais harmônicos (f0 = 16.384 kHz)
- **Module:** **Sinal s(t) + FFT**
  - **Arquivo / File:** `hpg_core/signal_processing.py`
  - **Descrição / Description:** Sinal composto + decodificação FFT
- **Module:** **Verificação Espectral**
  - **Arquivo / File:** `hpg_core/spectral_verification.py`
  - **Descrição / Description:** Integridade de razões racionais
- **Module:** **HSL Auth**
  - **Arquivo / File:** `security/hsl_auth.py`
  - **Descrição / Description:** H-Challenge/Response 3 etapas (~200B)
- **Module:** **Detecção de Intrusão**
  - **Arquivo / File:** `security/intrusion_detection.py`
  - **Descrição / Description:** Desvio de fase Δφ > ε
- **Module:** **Rotação LFSR**
  - **Arquivo / File:** `security/key_rotation.py`
  - **Descrição / Description:** Rotação de chaves via LFSR
- **Module:** **Dashboard (Streamlit)**
  - **Arquivo / File:** `dashboard.py`
  - **Descrição / Description:** Dashboard interativo — pipeline real com 7
    seções
- **Module:** **Demo Web (Next.js 15)**
  - **Arquivo / File:** `demo-web/harmonic-demo/`
  - **Descrição / Description:** Simulação visual com React 19 + TailwindCSS 4

---

## [EN] What is Nautam?

Nautam is an IoT digital communication technology in development by Hubstry,
based on the **harmonic series** — the same mathematical principle that governs
how musical instruments produce sound. The underlying framework is the **HALE +
HPG Framework** (Harmonic Addressing & Labeling Equation + Harmonic Protocol
Grid).

Instead of devices competing for bandwidth, Nautam investigates assigning each
device its own precise communication slot derived mathematically from a master
frequency — like an orchestra where every musician plays in perfect relationship
to the conductor's beat.

**Current stage — digital proof of concept (TRL 3):**

- Mathematical model implemented: harmonic set H16 (159 ratios), Omnigrid (318
  addresses) and the 12-channel HPM table
- Coherent digital frame (HPM-D48 profile: 48 kHz, 480 samples, 16-bit PCM):
  normalized inner product between channel tones below 10⁻¹⁰ in the tested
  conditions
- Goertzel receiver for the known channels, characterized in reproducible
  synthetic noise sweeps
- Continuous public demonstration with real air-quality (AirNow via OpenAQ) and
  energy (ONS) data: **Nautam Live** panel at `/live`

**Validation agenda:** complete binary frame (preamble, synchronization,
integrity check, bit error rate); verifiable digital artifacts (published
PCM/WAV frames with hashes); real-world noise samples, subject to technical and
licensing feasibility; physical transmission and field performance with research
and industry partners.

Nautam does not position itself as a replacement for established IoT
connectivity such as LoRaWAN or NB-IoT. The research investigates where harmonic
channel organization brings measurable gains in specific applications.

---

## [PT-BR] O que é o Nautam?

Nautam é uma tecnologia de comunicação digital para IoT em desenvolvimento pela
Hubstry, baseada na **série harmônica** — o mesmo princípio matemático que
governa como instrumentos musicais produzem som. O framework subjacente é o
**Framework HALE + HPG** (Harmonic Addressing & Labeling Equation + Harmonic
Protocol Grid).

Em vez de dispositivos competirem por largura de banda, o Nautam investiga
atribuir a cada dispositivo seu próprio slot de comunicação preciso, derivado
matematicamente a partir de uma frequência mestra — como uma orquestra onde cada
músico toca em relação perfeita com a batida do regente.

**Estágio atual — prova de conceito digital (TRL 3, Technology Readiness Level,
nível de maturidade tecnológica):**

- Modelo matemático implementado: conjunto harmônico H16 (159 razões), Omnigrid
  (318 endereços) e tabela HPM de 12 canais
- Quadro digital coerente (perfil HPM-D48: 48 kHz, 480 amostras, PCM de 16
  bits): produto interno normalizado entre os tons dos canais abaixo de 10⁻¹⁰
  nas condições testadas
- Receptor Goertzel para os canais conhecidos, caracterizado em varreduras de
  ruído sintético reproduzíveis
- Demonstração pública contínua com dados reais de qualidade do ar (AirNow via
  OpenAQ) e de energia (ONS): painel **Nautam Live** em `/live`

**Agenda de validação:** quadro binário completo (preâmbulo, sincronização,
verificação de integridade, taxa de erro de bits); artefatos digitais
verificáveis (quadros PCM/WAV publicados com hashes); amostras de ruído do mundo
real, condicionadas à viabilidade técnica e de licenciamento; transmissão física
e desempenho em campo com parceiros de pesquisa e indústria.

O Nautam não se apresenta como substituto de tecnologias de conectividade IoT
estabelecidas, como LoRaWAN e NB-IoT. A pesquisa investiga em quais aplicações a
organização harmônica dos canais traz ganhos mensuráveis.

---

## [EN] Architecture

```text
iot-protocol-hubstry/
│
├── dashboard.py                 # Streamlit interactive dashboard (real pipeline)
├── requirements.txt             # Python dependencies (streamlit, numpy, plotly)
│
├── demo-web/
│   └── harmonic-demo/          # Visual simulation dashboard
│       ├── app/                # Next.js 15 App Router
│       ├── components/         # React 19 components
│       └── ...                 # TailwindCSS 4
│
├── hale_core/                  # HALE - Harmonic Addressing & Latency Engine
│   ├── hale_equation.py        # Core pipeline: f0 → H → h → ψ → c → M → g
│   └── psi_functions.py        # 4 addressing functions (ψ1-ψ4)
│
├── hpg_core/                   # HPG - Harmonic Protocol Grid
│   ├── omnigrid.py             # 2D Omnigrid: H_N × {-1, +1} with Euler totient
│   ├── hpm_config.py           # HPM 1.0 channel table (12 channels)
│   ├── signal_processing.py    # Composite signal s(t) + FFT decoding
│   └── spectral_verification.py # Rational ratio integrity
│
├── security/                   # HPG-Sec - Acoustic security layer
│   ├── hsl_auth.py             # H-Challenge/Response 3-step protocol (~200B)
│   ├── intrusion_detection.py  # Phase deviation detection
│   └── key_rotation.py         # LFSR key rotation
│
├── docs/
│   ├── architecture.md         # 4-layer protocol architecture
│   ├── en/                     # English documentation
│   └── pt/                     # Portuguese documentation
│
├── LICENSE                     # BSL 1.1
└── README.md                   # This file
```

### Protocol layers | Camadas do Protocolo

- **Layer:** **L1**
  - **Name:** HPG Core
  - **EN Description:** Master frequency, harmonic slot assignment,
    orthogonality engine
  - **PT Descrição:** Frequência mestra, atribuição de slots harmônicos, motor
    de ortogonalidade
- **Layer:** **L2**
  - **Name:** HPG Signal
  - **EN Description:** Composite signal s(t), FFT decoding, spectral
    verification
  - **PT Descrição:** Sinal composto s(t), decodificação FFT, verificação
    espectral
- **Layer:** **L3**
  - **Name:** HALE
  - **EN Description:** Device addressing, latency management, synchronization
    via ψ functions
  - **PT Descrição:** Endereçamento de dispositivos, gerenciamento de latência,
    sincronização via funções ψ
- **Layer:** **L4**
  - **Name:** HPG-Sec
  - **EN Description:** Timbral signature authentication, spectral intrusion
    detection, LFSR key rotation
  - **PT Descrição:** Autenticação por assinatura timbral, detecção de intrusão
    espectral, rotação de chaves LFSR

---

## [EN] Mathematical Concepts

### Rational Harmonic Subdivision Set

H_N = { a/b ∈ Q⁺ : gcd(a, b) = 1, b ≤ N, a ≤ N }

Cardinality: |H_N| = 2 · Σ φ(b) − 1 for b = 1 to N, where φ is Euler's totient
function (fractions above and below 1 mirror each other; 1/1 is counted once).

Example: |H_16| = 159 unique ratios.

### Omnigrid

O_N = H_N × {-1, +1}

|O_16| = 159 × 2 = 318 bidimensional addresses.

### Composite Signal

s(t) = Σ Aₖ sin(2π(aₖ/bₖ)f₀t + φₖ)

### Channel Priority

P(a/b) = 1 / (a + b)

### Resynchronization Period

T_sync = lcm(b₁, b₂, ...) / f₀

---

## [PT-BR] Conceitos Matemáticos

### Conjunto Harmônico Racional

H_N = { a/b ∈ Q⁺ : gcd(a, b) = 1, b ≤ N, a ≤ N }

Cardinalidade: |H_N| = 2 · Σ φ(b) − 1 para b = 1 até N, onde φ é a função
totiente de Euler (as frações acima e abaixo de 1 se espelham; 1/1 conta uma
vez).

Exemplo: |H_16| = 159 razões únicas.

### Omnigrid (PT-BR)

O_N = H_N × {-1, +1}

|O_16| = 159 × 2 = 318 endereços bidimensionais.

### Sinal Composto

s(t) = Σ Aₖ sin(2π(aₖ/bₖ)f₀t + φₖ)

### Prioridade de Canal

P(a/b) = 1 / (a + b)

### Período de Ressincronização

T_sync = mmc(b₁, b₂, ...) / f₀

---

## [EN] Running the Protocol

### Interactive Dashboard (Streamlit) — Real Pipeline

The Streamlit dashboard executes the **actual HALE + HPG pipeline** in real time
— no mock data, no simulation. Every computation (harmonic grid, signal
generation, FFT decoding, authentication, intrusion detection) uses the real
formulas published in the Zenodo papers.

```bash
git clone https://github.com/guilherme-machado-ceo/iot-protocol-hubstry.git
cd iot-protocol-hubstry
pip install -r requirements.txt
streamlit run dashboard.py
```

Opens at **<http://localhost:8501>** — the dashboard opens automatically in your
browser.

> Requires Python 3.10+ installed.

**Dashboard sections (7 interactive modules):**

- **Visão Geral:** Protocol overview: H_N cardinality, O_N addresses, 4-layer
  architecture
- **HALE Pipeline:** Full pipeline f₀ → H → h → ψ → c → M → g with selectable ψ
  functions
- **Omnigrid 2D:** 2D address space O_N = H_N × {-1, +1} visualization
- **Sinal Composto + FFT:** Real composite signal s(t) generation + FFT spectral
  decoding
- **Segurança (HSL):** HSL Challenge/Response authentication protocol (~200
  bytes)
- **Detecção de Intrusão:** Phase deviation intrusion detection (Δφ > ε)
- **Rotação de Chaves (LFSR):** LFSR-based cryptographic key rotation engine

See [README_DASHBOARD.md](README_DASHBOARD.md) for full dashboard documentation.

**Nautam site:**
[nautam-iot-protocol-site](https://guilherme-machado-ceo.github.io/nautam-iot-protocol-site/)

### Visual Simulation (Next.js 15)

> **Important:** The Next.js web dashboard is a **visual simulation** of the
> harmonic protocol concept — designed for investor presentations and marketing
> materials. It displays mock data (metrics, channel activity) and does **not**
> execute the actual HALE/HPG pipeline. For the real protocol, use the Streamlit
> dashboard above.

```bash
cd iot-protocol-hubstry/demo-web/harmonic-demo
npm install
npm run dev
```

Opens at **<http://localhost:3000>**

> Requires Node.js 18+ installed.

### Python Modules (Programmatic API)

The core modules can also be used directly in Python code — no Streamlit
required:

```python
from hpg_core.omnigrid import compute_hn, cardinality_hn, omnigrid_2d
from hpg_core.hpm_config import HPM10Config, get_channel_table
from hpg_core.signal_processing import generate_composite_signal
from hale_core.hale_equation import HALEPipeline

# Compute H_16
h16 = compute_hn(16)
print(f"|H_16| = {cardinality_hn(16)}")  # 159

# HPM 1.0 channel table
config = HPM10Config()
table = get_channel_table()
for ch in table[:3]:
    print(f"  CH{ch['id']}: {ch['ratio']} = {ch['frequency_hz']:.1f} Hz")

# Full HALE pipeline
pipeline = HALEPipeline(f0=16384.0, max_denominator=16)
result = pipeline.execute(divisors=[1, 2, 3, 4, 5])
print(f"Grid size: {result.grid_size}")
print(f"Omnigrid addresses: {result.omnigrid_size}")
print(f"Resync period: {result.resync_period * 1000:.4f} ms")
```

---

## [PT-BR] Executando o Protocolo

### Dashboard Interativo (Streamlit) — Pipeline Real

O dashboard Streamlit executa o **pipeline HALE + HPG real** em tempo real — sem
dados simulados, sem mock. Cada computação (grade harmônica, geração de sinal,
decodificação FFT, autenticação, detecção de intrusão) usa as fórmulas reais
publicadas nos papers Zenodo.

```bash
git clone https://github.com/guilherme-machado-ceo/iot-protocol-hubstry.git
cd iot-protocol-hubstry
pip install -r requirements.txt
streamlit run dashboard.py
```

Abre em **<http://localhost:8501>** — o dashboard abre automaticamente no
navegador.

> Requer Python 3.10+ instalado.

**Seções do dashboard (7 módulos interativos):**

- **Visão Geral:** Visão geral do protocolo: cardinalidade H_N, endereços O_N,
  arquitetura 4 camadas
- **HALE Pipeline:** Pipeline completa f₀ → H → h → ψ → c → M → g com funções ψ
  selecionáveis
- **Omnigrid 2D:** Visualização do espaço de endereços 2D O_N = H_N × {-1, +1}
- **Sinal Composto + FFT:** Geração real do sinal composto s(t) + decodificação
  espectral FFT
- **Segurança (HSL):** Protocolo de autenticação HSL Challenge/Response (~200
  bytes)
- **Detecção de Intrusão:** Detecção de intrusão por desvio de fase (Δφ > ε)
- **Rotação de Chaves (LFSR):** Motor de rotação de chaves criptográficas via
  LFSR

Veja [README_DASHBOARD.md](README_DASHBOARD.md) para documentação completa do
dashboard.

**Site Nautam:**
[nautam-iot-protocol-site](https://guilherme-machado-ceo.github.io/nautam-iot-protocol-site/)

### Simulação Visual (Next.js 15)

> **Importante:** O dashboard web Next.js é uma **simulação visual** do conceito
> do protocolo harmônico — projetado para apresentações a investidores e
> materiais de marketing. Exibe dados simulados (métricas, atividade de canais)
> e **não** executa o pipeline HALE/HPG real. Para o protocolo real, use o
> dashboard Streamlit acima.

```bash
cd iot-protocol-hubstry/demo-web/harmonic-demo
npm install
npm run dev
```

Abre em **<http://localhost:3000>**

> Requer Node.js 18+ instalado.

### Módulos Python (API Programática)

Os módulos core também podem ser usados diretamente em código Python — sem
necessidade do Streamlit:

```python
from hpg_core.omnigrid import compute_hn, cardinality_hn, omnigrid_2d
from hpg_core.hpm_config import HPM10Config, get_channel_table
from hpg_core.signal_processing import generate_composite_signal
from hale_core.hale_equation import HALEPipeline

# Calcular H_16
h16 = compute_hn(16)
print(f"|H_16| = {cardinality_hn(16)}")  # 159

# Tabela de canais HPM 1.0
config = HPM10Config()
table = get_channel_table()
for ch in table[:3]:
    print(f"  CH{ch['id']}: {ch['ratio']} = {ch['frequency_hz']:.1f} Hz")

# Pipeline HALE completo
pipeline = HALEPipeline(f0=16384.0, max_denominator=16)
result = pipeline.execute(divisors=[1, 2, 3, 4, 5])
print(f"Grid size: {result.grid_size}")
print(f"Endereços Omnigrid: {result.omnigrid_size}")
print(f"Período de ressync: {result.resync_period * 1000:.4f} ms")
```

---

## [EN] Scientific Foundation

The Nautam protocol is grounded in peer-reviewed research published on Zenodo:

- **Publication:** HALE: Harmonic Addressing & Labeling Equation
  - **DOI:** [10.5281/zenodo.18901934](https://doi.org/10.5281/zenodo.18901934)
  - **License:** CC BY 4.0
  - **Description:** General-purpose mathematical framework for complex systems
- **Publication:** Harmonic Protocol Grid (HPG 1.0)
  - **DOI:** [10.5281/zenodo.19056387](https://doi.org/10.5281/zenodo.19056387)
  - **License:** CC BY 4.0
  - **Description:** Foundational specification of the HPG protocol family

**Author:** Guilherme Gonçalves Machado **ORCID:**
[0009-0008-1083-0784](https://orcid.org/0009-0008-1083-0784)

---

## [PT-BR] Fundamentação Científica

O protocolo Nautam é fundamentado em pesquisa revisada por pares publicada no
Zenodo:

- **Publicação:** HALE: Harmonic Addressing & Labeling Equation
  - **DOI:** [10.5281/zenodo.18901934](https://doi.org/10.5281/zenodo.18901934)
  - **Licença:** CC BY 4.0
  - **Descrição:** Framework matemático de propósito geral para sistemas
    complexos
- **Publicação:** Harmonic Protocol Grid (HPG 1.0)
  - **DOI:** [10.5281/zenodo.19056387](https://doi.org/10.5281/zenodo.19056387)
  - **Licença:** CC BY 4.0
  - **Descrição:** Especificação fundamental da família de protocolos HPG

**Autor:** Guilherme Gonçalves Machado **ORCID:**
[0009-0008-1083-0784](https://orcid.org/0009-0008-1083-0784)

---

## [EN] Protocol Family

Nautam is the commercial implementation of the HPG (Harmonic Protocol Grid)
family:

- **Variant:** **HPG-Core**
  - **Focus:** Base harmonic protocol
  - **Status:** Active
- **Variant:** **HPD-T**
  - **Focus:** Temperament-derived addressing (12-TET to Carrillo 96-tone)
  - **Status:** Research
- **Variant:** **HPG-R**
  - **Focus:** Humanoid robotics — harmonic hierarchy per body subsystem
  - **Status:** Research
- **Variant:** **HPG-Sec**
  - **Focus:** Acoustic cryptography — timbral PUF authentication
  - **Status:** Research
- **Variant:** **HPG-P**
  - **Focus:** Physical acoustics — inharmonic material signatures
  - **Status:** Research
- **Variant:** **HPG-D**
  - **Focus:** Pure digital / NCO implementation
  - **Status:** Active

---

## [PT-BR] Família de Protocolos

Nautam é a implementação comercial da família HPG (Harmonic Protocol Grid):

- **Variante:** **HPG-Core**
  - **Foco:** Protocolo harmônico base
  - **Status:** Ativo
- **Variante:** **HPD-T**
  - **Foco:** Endereçamento derivado de temperamento (12-TET até Carrillo 96
    tons)
  - **Status:** Pesquisa
- **Variante:** **HPG-R**
  - **Foco:** Robótica humanoide — hierarquia harmônica por subsistema corporal
  - **Status:** Pesquisa
- **Variante:** **HPG-Sec**
  - **Foco:** Criptografia acústica — autenticação PUF timbral
  - **Status:** Pesquisa
- **Variante:** **HPG-P**
  - **Foco:** Acústica física — assinaturas materiais inarmônicas
  - **Status:** Pesquisa
- **Variante:** **HPG-D**
  - **Foco:** Implementação puramente digital / NCO
  - **Status:** Ativo

---

## [EN] Applications under investigation

- Smart cities — traffic, energy, water, waste sensor networks
- Industrial IoT — factory automation, predictive maintenance, logistics
- Robotics — harmonic hierarchy for humanoid subsystem coordination
- Security — physical unclonable functions via timbral signatures
- Transport infrastructure — railway monitoring, port automation

---

## [PT-BR] Aplicações em investigação

- Cidades inteligentes — redes de sensores de trânsito, energia, água, resíduos
- IoT industrial — automação de fábricas, manutenção preditiva, logística
- Robótica — hierarquia harmônica para coordenação de subsistemas humanoides
- Segurança — funções fisicamente inclonáveis via assinaturas timbrais
- Infraestrutura de transporte — monitoramento ferroviário, automação portuária

---

## [EN] Institutional Partnerships

- **Microsoft:** Microsoft for Startups Founders Hub
- **Google:** Google Cloud for Startups
- **GitHub / Google:** Gemini via GitHub Education
- **Amazon:** AWS Activate
- **AIIA:** International Artificial Intelligence Industry Alliance (member
  since Jul 2025)

---

## [PT-BR] Parcerias Institucionais

- **Microsoft:** Microsoft for Startups Founders Hub
- **Google:** Google Cloud for Startups
- **GitHub / Google:** Gemini via GitHub Education
- **Amazon:** AWS Activate
- **AIIA:** International Artificial Intelligence Industry Alliance (membro
  desde Jul 2025)

---

## [EN] Hubstry Ecosystem | [PT-BR] Ecossistema Hubstry

This repository is part of the Hubstry ecosystem:

- **Repository:** **hubstry-security**
  - **Description:** Cybersecurity platform with HSL and PQC
  - **Link:**
    [GitHub](https://github.com/guilherme-machado-ceo/hubstry-security)
- **Repository:** **hubstry-hale-ecosystem**
  - **Description:** HALE mathematical framework
  - **Link:**
    [GitHub](https://github.com/guilherme-machado-ceo/hubstry-hale-ecosystem)
- **Repository:** **iot-protocol-hubstry**
  - **Description:** IoT Protocol / HPG (this repo)
  - **Link:**
    [GitHub](https://github.com/guilherme-machado-ceo/iot-protocol-hubstry)
- **Repository:** **qualia-hub-ecosystem**
  - **Description:** Qualia Hub Platform
  - **Link:**
    [GitHub](https://github.com/guilherme-machado-ceo/qualia-hub-ecosystem)

Este repositório faz parte do ecossistema Hubstry:

- **Repositório:** **hubstry-security**
  - **Descrição:** Plataforma de cibersegurança com HSL e PQC
  - **Link:**
    [GitHub](https://github.com/guilherme-machado-ceo/hubstry-security)
- **Repositório:** **hubstry-hale-ecosystem**
  - **Descrição:** Framework matemático HALE
  - **Link:**
    [GitHub](https://github.com/guilherme-machado-ceo/hubstry-hale-ecosystem)
- **Repositório:** **iot-protocol-hubstry**
  - **Descrição:** Protocolo IoT / HPG (este repo)
  - **Link:**
    [GitHub](https://github.com/guilherme-machado-ceo/iot-protocol-hubstry)
- **Repositório:** **qualia-hub-ecosystem**
  - **Descrição:** Plataforma Qualia Hub
  - **Link:**
    [GitHub](https://github.com/guilherme-machado-ceo/qualia-hub-ecosystem)

---

## [EN] License

This project's source code is licensed under the **Business Source License 1.1
(BSL 1.1)**. See [LICENSE](LICENSE).

- Free: reading, modifying, redistributing, non-production use, and
  non-commercial academic research, teaching or personal evaluation.
- Commercial license required: any other production use, including use by
  for-profit entities, hosted services, or embedding in products. Contact
  <guilhermemachado.ceo@hubstry.dev>.
- Each version converts to Apache License 2.0 four years after its first
  publication.
- Versions published before 2026-11-03 remain available under the license they
  were published with.

Copyright (c) 2024-2026 Guilherme Gonçalves Machado.

The papers below keep their own licenses (CC BY 4.0) and do not change the
license of the code.

> **Note on Paper 1:** The HALE equation is referenced from DOI:
> [10.5281/zenodo.18901934](https://doi.org/10.5281/zenodo.18901934) (CC BY 4.0)
> solely as theoretical motivation. The implementation is based on HPG 1.0 (DOI:
> [10.5281/zenodo.19056387](https://doi.org/10.5281/zenodo.19056387),
> CC BY 4.0).

---

## [PT-BR] Licença

O código-fonte deste projeto está licenciado sob a **Business Source License 1.1
(BSL 1.1, licença de código-fonte disponível)**. Veja [LICENSE](LICENSE).

- Livre: ler, modificar, redistribuir, usar fora de produção e usar em pesquisa
  acadêmica, ensino ou avaliação pessoal sem fins comerciais.
- Exige licença comercial: qualquer outro uso em produção, inclusive por
  empresas com fins lucrativos, como serviço hospedado ou embarcado em produtos.
  Contato: <guilhermemachado.ceo@hubstry.dev>.
- Cada versão passa automaticamente para a Apache License 2.0 quatro anos após
  sua primeira publicação.
- Versões publicadas antes de 03/11/2026 continuam disponíveis sob a licença com
  que foram publicadas.

Copyright (c) 2024-2026 Guilherme Gonçalves Machado.

Os papers abaixo mantêm suas próprias licenças (CC BY 4.0), que não alteram a
licença do código.

> **Nota sobre Paper 1:** A equação HALE é referenciada do paper DOI:
> [10.5281/zenodo.18901934](https://doi.org/10.5281/zenodo.18901934) (CC BY 4.0)
> unicamente como motivação teórica. A implementação é baseada no HPG 1.0 (DOI:
> [10.5281/zenodo.19056387](https://doi.org/10.5281/zenodo.19056387),
> CC BY 4.0).

---

**Nautam** by **Hubstry Deep Tech** | Fundada em 2023 | Brasil

Autor: **Guilherme Gonçalves Machado** ORCID:
[0009-0008-1083-0784](https://orcid.org/0009-0008-1083-0784)

[hubstry.dev](https://hubstry.dev) |
[Nautam site](https://guilherme-machado-ceo.github.io/nautam-iot-protocol-site/)
| <guilhermemachado@hubstry.onmicrosoft.com>
