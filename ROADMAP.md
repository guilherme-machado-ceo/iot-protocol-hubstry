# Nautam Roadmap

**EN** | [![Language: PT](https://img.shields.io/badge/lang-PT-green.svg)](ROADMAP.pt.md)

This roadmap records the verified baseline and the next evidence gates for Nautam.
It does not describe a production-ready physical protocol.

## Vision and scope

Nautam investigates harmonic organization for digital Internet of Things (IoT)
communication. Development is lean, software-first, and limited to one
measurable increment at a time.

The current result is a digital experimental proof of concept at Technology
Readiness Level (TRL) 3. The communication technology has not been validated on
a physical transmission path.

## Current baseline

### Maturity

- **TRL 3:** experimental proof of concept with reproducible digital evidence.
- **Channel:** emulated in software. Physical transmission, field energy use,
  and field interference have not been measured.
- **Data:** application inputs come from identified public sources. Source,
  license, timestamp, and eligibility remain part of each qualification gate.

### Mathematical and signal baseline

- **H16:** 159 irreducible ratios under the rectangular definition
  `1 <= a, b <= 16`.
- **Omnigrid:** 318 distinct addresses.
- **HPM-D48:** 12-channel digital profile at 48 kHz, with 480 samples per frame,
  16-bit Pulse-Code Modulation (PCM), a 6 kHz fundamental frequency, and a
  Goertzel receiver.
- Continuous integration checks the H16, Omnigrid, and HPM cardinalities.

### Available demonstrations

- Nautam Live processes eligible public observations through the digital signal
  path and an emulated channel.
- The [interactive web simulator](https://hubstry-harmonic-protocol.vercel.app/)
  remains a separate demonstration artifact.

## Application status

### Integrated tracks

- **Smart Air:** uses eligible air-quality observations from OpenAQ.
- **Smart Energy:** uses public data from the Brazilian National Electric System
  Operator (ONS).
- **Smart Mobility:** the experimental implementation is merged and disabled by
  default. It is opt-in through `LIVE_MOBILIDADE=1`, uses data from Rio de
  Janeiro's Municipal Department of Transportation (SMTR), and runs in a
  separate HPM-D48 logical frame over the emulated channel.
- **SMTR qualification:** the read-only qualifier and workflow are implemented.
  Operational qualification and map approval are pending; the mobility map is
  not approved.

### Tracks under qualification

- **Smart Climate:** source qualification is in progress. No candidate source
  has obtained a PASS result. A GitHub Codespaces retest reached CEMADEN and
  INMET, but both remain under technical and legal HOLD; there is no climate
  adapter or Nautam Live integration.

### Backlog

- **Smart Water:** backlog; no implementation is claimed.
- **Smart Coast:** backlog; no implementation is claimed.

## Validation roadmap

### Ordered digital gates

1. Keep H16 = 159, Omnigrid = 318, and the 12-channel HPM-D48 profile covered by
   automated invariant checks.
2. Complete and test binary framing, synchronization, integrity checking, and
   bit-error measurement before changing maturity claims.
3. Publish verifiable digital artifacts and their provenance when they satisfy
   the repository's evidence policy.
4. Finish SMTR qualification before approving a mobility map.
5. Integrate Smart Climate only after a documented source passes technical,
   licensing, provenance, and missing-data checks.
6. Consider Smart Water and Smart Coast only after the active track reaches its
   evidence gate.

### Physical validation

Physical validation remains planned as an external future condition. It depends
on equipment supplied by revenue, a partner, a grant, or a customer. Until a
physical test is completed, the project will continue to label the channel as
emulated and will not infer radio, energy, or field-interference performance.

## Software prototypes

### Raspberry Pi SDK

The Raspberry Pi SDK is an incomplete software prototype. Repository files do
not establish hardware execution, complete GPIO/I2C/SPI integration, or a
supported release. It is not evidence of a validated hardware implementation.

### Other code paths

The C++, Python, TypeScript, dashboard, and web demonstration paths are research
or application components at different levels of completeness. Their existence
does not raise the communication technology above TRL 3.

## Constraints and non-claims

### Operating constraints

- The project is bootstrap and operated by one founder.
- Work remains digital and lean. The roadmap does not commit to buying hardware,
  hiring staff, or running parallel long-duration programs.
- Physical work is conditional on externally supplied equipment and capacity.

### Claims not made

This roadmap does not promise production uptime, 10,000 channels, spectral
savings, hardware delivery, certification, regulatory approval, or a fixed
long-term schedule. Such claims require direct evidence and, where applicable,
independent or regulatory validation.

## Updates and contributions

### Update policy

This document changes when merged code, tests, qualification artifacts, or
physical measurements change the evidence baseline. Planned work remains
separate from implemented and qualified work.

### How to contribute

Use [GitHub Issues](https://github.com/guilherme-machado-ceo/iot-protocol-hubstry/issues)
for bounded proposals, defects, or evidence gaps. Contributions must preserve
English and Portuguese roadmap equivalence.

## Authorship, license, and contact

- **Project lead:** Guilherme Gonçalves Machado
- **Organization:** Hubstry Deep Tech
- **Contact:** [guilherme.ceo@hubstry.com](mailto:guilherme.ceo@hubstry.com)
- **Repository license:** [Business Source License 1.1](LICENSE), under the
  parameters stated in the license file
- **Copyright:** 2024-2026 Guilherme Gonçalves Machado
