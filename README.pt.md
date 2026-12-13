# Protocolo IoT Nautam

[![Language: EN](https://img.shields.io/badge/lang-EN-blue.svg)](README.md) |
**PT**

[![DOI: HPG 1.0](https://zenodo.org/badge/DOI/10.5281/zenodo.19056387.svg)](https://doi.org/10.5281/zenodo.19056387)
[![DOI: HALE](https://zenodo.org/badge/DOI/10.5281/zenodo.18901934.svg)](https://doi.org/10.5281/zenodo.18901934)
[![License: BSL 1.1](https://img.shields.io/badge/License-BSL_1.1-lightgrey.svg)](LICENSE)
[![Site](https://img.shields.io/badge/site-nautam--iot-blue.svg)](https://guilherme-machado-ceo.github.io/nautam-iot-protocol-site/)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](hale_core/)
[![Hubstry](https://img.shields.io/badge/by-Hubstry%20Deep%20Tech-0E8A7A.svg)](https://hubstry.dev)

> _Uma abordagem harmônica de comunicação digital para dispositivos conectados —
> construída sobre a matemática do som._

---

## Incrementos Recentes

- **Módulo:** **Pipeline HALE**
  - **Arquivo:** `hale_core/hale_equation.py`
  - **Descrição:** Pipeline: f0 → H → h → ψ → c → M → g
- **Módulo:** **Funções ψ1-ψ4**
  - **Arquivo:** `hale_core/psi_functions.py`
  - **Descrição:** 4 funções de endereçamento selecionáveis
- **Módulo:** **Omnigrid 2D**
  - **Arquivo:** `hpg_core/omnigrid.py`
  - **Descrição:** Grade O_N = H_N × {-1, +1} com Euler
- **Módulo:** **HPM 1.0**
  - **Arquivo:** `hpg_core/hpm_config.py`
  - **Descrição:** 12 canais harmônicos (f0 = 16.384 kHz)
- **Módulo:** **Sinal s(t) + FFT**
  - **Arquivo:** `hpg_core/signal_processing.py`
  - **Descrição:** Sinal composto + decodificação FFT
- **Módulo:** **Verificação Espectral**
  - **Arquivo:** `hpg_core/spectral_verification.py`
  - **Descrição:** Integridade de razões racionais
- **Módulo:** **HSL Auth**
  - **Arquivo:** `security/hsl_auth.py`
  - **Descrição:** H-Challenge/Response 3 etapas (~200B)
- **Módulo:** **Detecção de Intrusão**
  - **Arquivo:** `security/intrusion_detection.py`
  - **Descrição:** Desvio de fase Δφ > ε
- **Módulo:** **Rotação LFSR**
  - **Arquivo:** `security/key_rotation.py`
  - **Descrição:** Rotação de chaves via LFSR
- **Módulo:** **Demo Web (Next.js 15)**
  - **Arquivo:** `demo-web/harmonic-demo/`
  - **Descrição:** Dashboard interativo com React 19 + TailwindCSS 4

---

## Visão Geral

O **Nautam IoT Protocol** (nome comercial do **Framework HALE + HPG**) é uma
tecnologia de comunicação digital para IoT em desenvolvimento pela Hubstry,
baseada na **série harmônica** — o mesmo princípio matemático que governa como
instrumentos musicais produzem som.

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

## Arquitetura

```text
iot-protocol-hubstry/
│
├── demo-web/
│   └── harmonic-demo/          # Dashboard web interativo
│       ├── app/                # Next.js 15 App Router
│       ├── components/         # Componentes React 19
│       └── ...                 # TailwindCSS 4
│
├── hale_core/                  # HALE - Endereçamento Harmônico
│   ├── hale_equation.py        # Pipeline: f0 → H → h → ψ → c → M → g
│   └── psi_functions.py        # 4 funções de endereçamento (ψ1-ψ4)
│
├── hpg_core/                   # HPG - Grade de Protocolo Harmônico
│   ├── omnigrid.py             # Omnigrid 2D: H_N × {-1, +1} com totiente de Euler
│   ├── hpm_config.py           # Tabela de canais HPM 1.0 (12 canais)
│   ├── signal_processing.py    # Sinal composto s(t) + decodificação FFT
│   └── spectral_verification.py # Integridade de razões racionais
│
├── security/                   # HPG-Sec - Camada de segurança acústica
│   ├── hsl_auth.py             # H-Challenge/Response 3 etapas (~200B)
│   ├── intrusion_detection.py  # Detecção por desvio de fase
│   └── key_rotation.py         # Rotação de chaves via LFSR
│
├── server/                     # Servidor API Fastify (TypeScript)
│   ├── src/routes/             # Rotas da API
│   └── prisma/                 # Schema do banco (PostgreSQL)
│
├── src/                        # Implementação embarcada em C++
│   ├── main.cpp                # Proof-of-concept
│   └── security/               # Camada de segurança PQC
│
├── docs/
│   ├── architecture.md         # Arquitetura de 4 camadas
│   ├── en/                     # Documentação em inglês
│   └── pt/                     # Documentação em português
```

### Camadas do Protocolo

- **Camada:** **L1**
  - **Nome:** HPG Core
  - **Descrição:** Frequência mestra, atribuição de slots harmônicos, motor de
    ortogonalidade
- **Camada:** **L2**
  - **Nome:** HPG Signal
  - **Descrição:** Sinal composto s(t), decodificação FFT, verificação espectral
- **Camada:** **L3**
  - **Nome:** HALE
  - **Descrição:** Endereçamento de dispositivos, gerenciamento de latência,
    sincronização via funções ψ
- **Camada:** **L4**
  - **Nome:** HPG-Sec
  - **Descrição:** Autenticação por assinatura timbral, detecção de intrusão
    espectral, rotação de chaves LFSR

---

## Conceitos Matemáticos

### Conjunto Harmônico Racional

H_N = { a/b ∈ Q⁺ : gcd(a, b) = 1, b ≤ N, a ≤ N }

Cardinalidade: |H_N| = 2 · Σ φ(b) − 1 para b = 1 até N (as frações acima e
abaixo de 1 se espelham; 1/1 conta uma vez)

Onde φ(b) é a função totiente de Euler.

Exemplo: |H_16| = 159 razões únicas.

### Omnigrid

O_N = H_N × {-1, +1}

|O_16| = 159 × 2 = 318 endereços bidimensionais.

### Sinal Composto

s(t) = Σ Aₖ sin(2π(aₖ/bₖ)f₀t + φₖ)

### Prioridade de Canal

P(a/b) = 1 / (a + b)

### Período de Ressincronização

T_sync = mmc(b₁, b₂, ...) / f₀

---

## Executando o Demo

### Dashboard Web (Next.js 15)

```bash
git clone https://github.com/guilherme-machado-ceo/iot-protocol-hubstry.git
cd iot-protocol-hubstry/demo-web/harmonic-demo
npm install
npm run dev
```

Abre em **<http://localhost:3000>**

> Requer Node.js 18+ instalado.

**Site Nautam:**
[nautam-iot-protocol-site](https://guilherme-machado-ceo.github.io/nautam-iot-protocol-site/)

> **Importante:** O dashboard web é uma **simulação visual** do conceito do
> protocolo harmônico — projetado para demonstração e apresentações a
> investidores. Exibe dados simulados (métricas, atividade de canais) e não
> executa o pipeline HALE/HPG real. Para a implementação real do protocolo, veja
> os **módulos Python** abaixo.

### Módulos Python

```python
# Não é necessário requirements.txt — os módulos core usam apenas a biblioteca padrão
# Opcional: pip install numpy  (para FFT em signal_processing.py)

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
print(f"Grid size: {result['grid_size']}")
```

---

## Fundamentação Científica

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

## Família de Protocolos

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

## Aplicações em investigação

- Cidades inteligentes — redes de sensores de trânsito, energia, água, resíduos
- IoT industrial — automação de fábricas, manutenção preditiva, logística
- Robótica — hierarquia harmônica para coordenação de subsistemas humanoides
- Segurança — funções fisicamente inclonáveis via assinaturas timbrais
- Infraestrutura de transporte — monitoramento ferroviário, automação portuária

---

## Parcerias Institucionais

- **Microsoft:** Microsoft for Startups Founders Hub
- **Google:** Google Cloud for Startups
- **GitHub / Google:** Gemini via GitHub Education
- **Amazon:** AWS Activate
- **AIIA:** International Artificial Intelligence Industry Alliance (membro
  desde Jul 2025)

---

## Ecossistema Hubstry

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

## Licença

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

**Nautam** por **Hubstry Deep Tech** | Fundada em 2023 | Brasil

Autor: **Guilherme Gonçalves Machado** ORCID:
[0009-0008-1083-0784](https://orcid.org/0009-0008-1083-0784)

[hubstry.dev](https://hubstry.dev) |
[Site Nautam](https://guilherme-machado-ceo.github.io/nautam-iot-protocol-site/)
| <guilhermemachado@hubstry.onmicrosoft.com>
