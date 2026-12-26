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

The current milestone is a **Technology Readiness Level (TRL) 3 digital
experimental proof of concept**. Demonstrated capabilities include the harmonic
address space, coherent digital frames, software reception, and integration with
qualified public data sources. The next maturity gates cover complete framing,
source qualification, reproducible artifacts, and validation on a physical
channel. Established connectivity such as LoRaWAN and NB-IoT remains a technical
benchmark for future comparative studies.

## Verified baseline

- **Maturity:** TRL 3, supported by reproducible digital evidence.
- **H16:** 159 irreducible ratios under the rectangular definition.
- **Omnigrid:** 318 addresses formed from H16 and two polarities.
- **HPM-D48:** 12 channels at 48 kHz, 480 samples per 10 ms frame, a 6 kHz
  fundamental frequency, 16-bit Pulse-Code Modulation (PCM), a Goertzel
  receiver, and Fast Fourier Transform (FFT) diagnostics.
- **Channel:** emulated in software, with synthetic noise applied to digital
  PCM. Current evidence covers the digital path; radio range, energy, and field
  interference belong to the physical-validation stage.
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

## Elo: audio link in software

`nautam_elo/` carries a real weather reading in a 1.2-second audio frame and
recovers it with error checking, over an emulated channel. Version 2 adds
stronger synchronization, compact data, and error correction, which account for
its gain over version 1. In message recovery the harmonic grid performed on par
with a uniform grid; its role in Nautam is **addressing with meaning**, where
the position in the series identifies country, place, and sensor.

## Application status

| Track | Current evidence status |
| --- | --- |
| Smart Air | Eligible OpenAQ observations are integrated. |
| Smart Energy | Public ONS data are integrated. |
| Smart Mobility | Experimental, merged, opt-in; approval pending. |
| SMTR qualification | Read-only qualifier implemented; approval pending. |
| Smart Climate | Sources under qualification; no PASS result. |
| Smart Water | Candidate; independent qualification may run in parallel. |
| Smart Coast | NOAA CO-OPS is a DT-06 qualification candidate. |

Smart Air currently uses eligible AirNow observations from the United States
through OpenAQ. Smart Energy uses data from Brazil's National Electric System
Operator (ONS). Smart Mobility is enabled only with `LIVE_MOBILIDADE=1` and
uses a separate HPM-D48 logical frame over the emulated channel.

The Rio de Janeiro Municipal Department of Transportation (SMTR) adapter,
read-only qualifier, and workflow are implemented. Operational qualification,
homologation, and mobility-map approval remain pending. Smart Climate advances
through source qualification before integration. In the GitHub Codespaces
retest, both origins responded. CEMADEN reported that its token parameter could
not be empty; INMET exposed the station inventory, while observation requests
returned no data without a token. These are operational observations from the
retest, not confirmation of official authentication contracts. Both sources
remain under technical and legal HOLD while licensing is unresolved.

Smart Water and Smart Coast are independent candidates. Their qualification may
advance in parallel within available agent capacity, dependency boundaries,
file isolation, and scientific gates. At most one vertical may be in active
implementation at a time. A vertical in HOLD because of an external dependency
does not consume that implementation slot. NOAA CO-OPS is a candidate for
Smart Coast qualification in NAUTAM-DT-06; no implementation is approved in
advance.

## Interfaces and scope

This capacity-interface matrix distinguishes implemented capability from the
evidence that each surface can provide.

| Interface | Capability | Evidence boundary |
| --- | --- | --- |
| GitHub Pages | External project site | Institutional project overview. |
| Next.js / Vercel | Real public data | ONS and SMTR readings; digital path. |
| Streamlit | Math and real data | ONS and SMTR readings; emulated channel. |
| Nautam Live | Real public data | Emulated-channel processing. |
| Swagger `/docs` | OpenAPI interface | API contract on a configured host. |
| `nautam_kit` | Virtual devices, software only | Example values; no hardware. |
| Scientific repository | Related work | Separate repository and scope. |
| Zenodo | Citable DOI records | Review is a separate evidence gate. |

Documented public targets are the external
[GitHub Pages site][nautam-site], [Next.js demo][vercel-demo], and
[Streamlit dashboard][streamlit-app]. These links identify the documented
public surfaces; their current deployment state is maintained by the respective
hosts and can be verified there.

The Streamlit dashboard and the Next.js demo read public data from ONS (energy)
and SMTR (Rio de Janeiro buses) and show no substitute values when a source is
unavailable. Nautam Live stores and processes eligible real public observations
through digital signal processing and an **emulated software channel**. The
Fastify application defines Nautam Live at `/live` and Swagger/OpenAPI at
`/docs` on a configured API host.

## Architecture

```text
iot-protocol-hubstry/
├── dashboard.py                  # Streamlit: math and real public data
├── demo-web/harmonic-demo/       # Next.js demo with real public data
├── hale_core/                    # HALE addressing pipeline
├── hpg_core/                     # HPG grid and signal processing
├── server/src/live/              # Real-data ingestion and HPM-D48 path
├── server/src/index.ts           # Fastify, Nautam Live, and Swagger
├── nautam_kit/                   # Virtual store: devices, addresses, audit trail
├── nautam_elo/                   # Audio link in software (emulated channel)
├── security/                     # Device authentication (experimental)
└── docs/                         # English and Portuguese documentation
```

The HPM-D48 path generates and receives digital frames and applies an emulated
Additive White Gaussian Noise (AWGN) channel. The Python, TypeScript,
dashboard, and web paths contribute complementary evidence to the TRL 3 digital
baseline. Validation on a physical channel is the next stage for radio, energy,
range, and field-interference measurements.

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

Open `<http://localhost:8501>`. The signal section reads real public data
and needs internet access; the channel is emulated.

Run the Next.js demo:

```bash
cd demo-web/harmonic-demo
npm install
npm run dev
```

Open `<http://localhost:3000>`. It reads the public sources directly and
does not depend on the Nautam Live API.

## API and device kit

The API implementation uses Fastify. On a configured API host, `/live` presents
the Nautam Live path and `/docs` presents Swagger/OpenAPI documentation. These
runtime paths are intentionally shown as code rather than relative links,
because this README does not define or attest a public API host.

[`nautam_kit/`](nautam_kit/README.md) runs a virtual store with
`python3 -m nautam_kit`, with nothing to install. Virtual devices authenticate,
exchange messages, and leave an audit trail, and each address tells the role and
station of its device. All values are examples.

## Scientific references

The following Zenodo records provide citable research artifacts. Scientific
review, independent reproduction, and physical-channel validation are separate
evidence gates. Each record retains its own stated license and does not change
the source-code license of this repository.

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
6. Advance independent Smart Water and Smart Coast qualifications within the
   controlled-parallelism policy. NOAA CO-OPS is a Smart Coast candidate for
   NAUTAM-DT-06; qualification does not pre-approve implementation.

Physical-channel validation remains planned as an external future condition.
It will extend the current digital evidence with radio, energy, range, and field
interference measurements when equipment is supplied by revenue, a partner, a
grant, or a customer.

## Hubstry, author, and related repositories

**Nautam** is developed by **Hubstry Deep Tech**, founded in 2024 in Brazil.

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
[vercel-demo]: https://iot-protocol-hubstry.vercel.app/
