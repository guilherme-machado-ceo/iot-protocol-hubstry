# Nautam IoT Protocol

**EN** | [![Language: PT](https://img.shields.io/badge/lang-PT-green.svg)](README.pt.md)

HALE + HPG Framework: Harmonic Addressing and Protocol Grid for IoT

[![DOI: HPG 1.0](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.19056387-blue.svg)](https://doi.org/10.5281/zenodo.19056387)
[![DOI: HALE](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.18901934-blue.svg)](https://doi.org/10.5281/zenodo.18901934)
[![License: BSL 1.1](https://img.shields.io/badge/License-BSL_1.1-lightgrey.svg)](LICENSE)
[![Site](https://img.shields.io/badge/site-nautam--iot-blue.svg)](https://guilherme-machado-ceo.github.io/nautam-iot-protocol-site/)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](hale_core/)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B.svg)](dashboard.py)
[![Next.js 15](https://img.shields.io/badge/Sim_Web-Next.js_15-black.svg)](demo-web/harmonic-demo/)
[![Hubstry](https://img.shields.io/badge/by-Hubstry%20Deep%20Tech-0E8A7A.svg)](https://hubstry.dev)

> A harmonic approach to digital communication for connected devices, built on
> the mathematics of sound.

## Overview

Nautam is an Internet of Things (IoT) digital communication technology under
research and development by **Hubstry Deep Tech**. Its HALE + HPG framework
investigates mathematically derived harmonic addressing and channel
organization. Its model uses rational relationships in the harmonic series. The
repository implements static channel mapping and spectral analysis;
omnichannel routing across physical media remains a research scope.

The project is a **Technology Readiness Level (TRL) 3 digital experimental proof
of concept**. It is not a production-ready physical protocol and does not claim
to replace established connectivity such as LoRaWAN or NB-IoT. Existing code,
merged features, and public URLs do not by themselves prove a current deploy,
production availability, physical transmission, or field performance.

## Verified baseline

- **Maturity:** TRL 3, supported by reproducible digital evidence.
- **H16:** 159 irreducible ratios under the rectangular definition.
- **Omnigrid:** 318 addresses formed from H16 and two polarities.
- **HPM-D48:** 12 channels at 48 kHz, 480 samples per 10 ms frame, a 6 kHz
  fundamental frequency, 16-bit Pulse-Code Modulation (PCM), a Goertzel
  receiver, and Fast Fourier Transform (FFT) diagnostics.
- **Channel:** emulated in software. The current path adds synthetic noise to
  digital PCM; it does not measure radio range, energy, or field interference.
- **Physical path:** validation on a physical channel is planned as a future
  external condition, subject to equipment supplied by revenue, a partner, a
  grant, or a customer.

## Mathematical model

The rectangular rational harmonic set is:

```text
H_N = { a/b ∈ Q⁺ : gcd(a, b) = 1, 1 ≤ a ≤ N, 1 ≤ b ≤ N }
```

Its cardinality is:

```text
|H_N| = 2 · Σ φ(b) − 1, for b = 1 ... N
|H_16| = 159
```

The two-dimensional Omnigrid adds polarity:

```text
O_N = H_N × {-1, +1}
|O_16| = 159 × 2 = 318
```

Related signal equations implemented by the research code include:

```text
s(t) = Σ Aₖ sin(2π(aₖ/bₖ)f₀t + φₖ)
P(a/b) = 1 / (a + b)
T_sync = lcm(b₁, b₂, ...) / f₀
```

## Application status

| Track | Current evidence status |
| --- | --- |
| Smart Air | Eligible OpenAQ observations are integrated. |
| Smart Energy | Public ONS data are integrated. |
| Smart Mobility | Experimental, merged, disabled by default, and opt-in. |
| SMTR qualification | Read-only qualifier implemented; approval pending. |
| Smart Climate | Sources under qualification; no PASS result. |
| Smart Water | Backlog; no implementation claimed. |
| Smart Coast | Backlog; no implementation claimed. |

Smart Air currently uses eligible AirNow observations from the United States
through OpenAQ. Smart Energy uses data from Brazil's National Electric System
Operator (ONS). Smart Mobility is enabled only with `LIVE_MOBILIDADE=1` and
uses a separate HPM-D48 logical frame over the emulated channel.

The Rio de Janeiro Municipal Department of Transportation (SMTR) adapter,
read-only qualifier, and workflow are implemented. Operational qualification,
homologation, and mobility-map approval remain pending. Smart Climate cannot be
integrated until a source receives a documented PASS result. A GitHub
Codespaces retest reached CEMADEN and INMET, but both remain under technical and
legal HOLD because observations require a token and no applicable data license
was located.

## Interfaces and scope

This capacity-interface matrix distinguishes implemented capability from the
evidence that each surface can provide.

| Interface | Capability | Evidence boundary |
| --- | --- | --- |
| GitHub Pages | External project site | Does not prove protocol runtime. |
| Next.js / Vercel | Visual simulation | Uses simulated metrics and activity. |
| Streamlit | Real math; simulated data | No device or physical signal path. |
| Nautam Live | Real public data | Processing uses an emulated channel. |
| Swagger `/docs` | OpenAPI interface | Available only on the API host. |
| Raspberry Pi SDK | Incomplete prototype | Not a supported hardware release. |
| Scientific repository | Related work | Separate repository and scope. |
| Zenodo | Citable DOI records | No peer-review claim is made. |

Documented public targets are the external
[GitHub Pages site][nautam-site], [Next.js simulation][vercel-demo], and
[Streamlit dashboard][streamlit-app]. Their presence in this README or in merged
configuration does not assert that they are currently deployed, reachable, or
up to date.

The Streamlit dashboard executes the repository's HALE/HPG mathematics and
Python implementation, but its inputs and application data are simulated. It
must not be described as "no simulation." Nautam Live instead processes
eligible real public-source observations through real digital processing and an
**emulated software channel**. The Fastify application exposes Nautam Live at
`/live` and Swagger/OpenAPI at `/docs` on the same API host; no canonical public
API origin is asserted here.

## Architecture

```text
iot-protocol-hubstry/
├── dashboard.py                  # Streamlit: real math, simulated inputs
├── demo-web/harmonic-demo/       # Next.js visual simulation
├── hale_core/                    # HALE addressing pipeline
├── hpg_core/                     # HPG grid and signal processing
├── server/src/live/              # Real-data ingestion and HPM-D48 path
├── server/src/index.ts           # Fastify, Nautam Live, and Swagger
├── sdk/raspberry-pi/             # Incomplete software prototype
├── security/                     # Experimental security components
└── docs/                         # English and Portuguese documentation
```

The HPM-D48 path generates and receives digital frames and applies an emulated
Additive White Gaussian Noise (AWGN) channel. The C++, Python, TypeScript,
dashboard, and web paths have different completeness levels. Their coexistence
does not raise the communication technology above TRL 3.

## Run locally

Clone the repository once:

```bash
git clone https://github.com/guilherme-machado-ceo/iot-protocol-hubstry.git
cd iot-protocol-hubstry
```

Run the Streamlit mathematical dashboard:

```bash
pip install -r requirements.txt
streamlit run dashboard.py
```

Open `<http://localhost:8501>`. The implementation and calculations are real;
the dashboard inputs and application data are simulated.

Run the Next.js visual simulation:

```bash
cd demo-web/harmonic-demo
npm install
npm run dev
```

Open `<http://localhost:3000>`. This interface is a simulation and does not
execute the Nautam Live real-data path.

## API and SDK

The API implementation uses Fastify. On a configured API host, `/live` presents
the Nautam Live path and `/docs` presents Swagger/OpenAPI documentation. These
runtime paths are intentionally shown as code rather than relative links,
because this README does not define or attest a public API host.

The Raspberry Pi SDK under `sdk/raspberry-pi/` is an incomplete prototype. It
references communication, sensor, and utility modules that are not present. It
does not establish a working package, complete GPIO/I2C/SPI integration,
physical execution, or a supported release.

## Scientific references

The following Zenodo records provide citable research artifacts. A DOI record is
not evidence of peer review, independent validation, or physical validation.
Each record retains its own stated license and does not change the source-code
license of this repository.

- **Harmonic Protocol Grid (HPG 1.0):**
  [10.5281/zenodo.19056387](https://doi.org/10.5281/zenodo.19056387)
- **HALE: Harmonic Addressing & Labeling Equation:**
  [10.5281/zenodo.18901934](https://doi.org/10.5281/zenodo.18901934)
- **Related scientific repository:**
  [Hubstry HALE Ecosystem][hale-repository]

The HALE repository is external related work. It is not bundled into this
repository and is not presented as proof of peer review or protocol validation.

## Validation roadmap

The ordered digital evidence gates are:

1. Keep H16 = 159, Omnigrid = 318, and HPM-D48 invariants under automated tests.
2. Complete binary framing, synchronization, integrity checks, and bit-error
   measurement before changing maturity claims.
3. Publish verifiable digital artifacts and provenance when they meet the
   repository evidence policy.
4. Complete SMTR operational qualification and homologation before approving
   the Smart Mobility map.
5. Integrate Smart Climate only after a source passes technical, licensing,
   provenance, and missing-data qualification.
6. Keep Smart Water and Smart Coast in backlog until active tracks reach their
   evidence gates.

Physical-channel validation remains planned, but only as an external future
condition. Until measurements exist, the project will continue to label the
channel as emulated and will not infer radio, energy, range, or field
interference performance.

## Hubstry, author, and related repositories

**Nautam** is developed by **Hubstry Deep Tech**, founded in 2023 in Brazil.

- **Author and project lead:** Guilherme Gonçalves Machado
- **ORCID:**
  [0009-0008-1083-0784](https://orcid.org/0009-0008-1083-0784)
- **Hubstry:** [hubstry.dev](https://hubstry.dev)
- **This repository:** [iot-protocol-hubstry][nautam-repository]
- **Related scientific repository:** [hubstry-hale-ecosystem][hale-repository]

## License

The source code is available under the **Business Source License 1.1
(BSL 1.1)**. See [LICENSE](LICENSE).

- Reading, copying, modification, redistribution, non-production use, and
  non-commercial academic research, teaching, or personal evaluation are
  permitted under the license terms.
- Any other production use, including a hosted service or incorporation into a
  product, requires a commercial license. Contact
  <guilhermemachado.ceo@hubstry.dev>.
- Each version changes to Apache License 2.0 four years after its first
  publication.
- Versions published before 2026-11-03 remain under the license with which they
  were published.

Copyright (c) 2024-2026 Guilherme Gonçalves Machado / Hubstry Deep Tech.

The Zenodo artifacts retain their own licenses; they do not change the BSL 1.1
license of this repository's source code.

[hale-repository]: https://github.com/guilherme-machado-ceo/hubstry-hale-ecosystem
[nautam-repository]: https://github.com/guilherme-machado-ceo/iot-protocol-hubstry
[nautam-site]: https://guilherme-machado-ceo.github.io/nautam-iot-protocol-site/
[streamlit-app]: https://nautam-iot-protocol.streamlit.app/
[vercel-demo]: https://hubstry-harmonic-protocol.vercel.app/
