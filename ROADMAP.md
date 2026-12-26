# Nautam Roadmap

**EN** | [![Language: PT](https://img.shields.io/badge/lang-PT-green.svg)](ROADMAP.pt.md)

This roadmap records the verified baseline and the next evidence gates for
Nautam. It organizes the evolution from digital proof of concept to
physical-channel validation and qualified vertical applications.

## Vision and scope

Nautam investigates harmonic organization for digital Internet of Things (IoT)
communication. Development is lean and software-first, with at most one vertical
in active implementation at a time. Independent source qualifications may
proceed in parallel within available agent capacity and isolation boundaries.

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
- [Nautam LATAM](https://iot-protocol-hubstry.vercel.app/latam) turns real weather
  near 12 Latin American ports into audio and decodes it in the browser.
- The [web demo](https://iot-protocol-hubstry.vercel.app/) reads real public
  data from ONS and SMTR.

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
  has obtained a PASS result. In the GitHub Codespaces retest, CEMADEN reported
  an empty token parameter, while INMET exposed the station inventory but
  returned no observations without a token. These are operational observations,
  not confirmation of official authentication contracts. Both remain under
  technical and legal HOLD, and there is no climate adapter or Nautam Live
  integration.

### Candidate verticals

- **Smart Water:** candidate for a future bounded qualification. No date or
  implementation commitment is assigned.
- **Smart Coast:** NOAA CO-OPS is a candidate source for qualification in
  NAUTAM-DT-06. Qualification does not pre-approve an implementation or delivery
  date.

### Controlled parallelism

- At most one vertical may be in active implementation at a time.
- Source qualifications may run in parallel when agent capacity, dependencies,
  file isolation, and scientific gates permit.
- A vertical in HOLD because of an external dependency does not occupy the
  active-implementation slot.
- Smart Climate therefore does not block Smart Coast qualification.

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
6. Advance independent Smart Water and Smart Coast qualifications under the
   controlled-parallelism policy, without assigning delivery dates or approving
   implementation in advance.

### Physical validation

Physical validation remains planned as an external future condition. It depends
on equipment supplied by revenue, a partner, a grant, or a customer. Until a
physical test is completed, the project will continue to label the channel as
emulated and will not infer radio, energy, or field-interference performance.

## Software prototypes

### Virtual device kit

`nautam_kit` demonstrates addressing, authentication, and auditing in software.
It replaces the incomplete Raspberry Pi SDK. Hardware support would need partner
equipment and is not planned in the current phase.

### Other code paths

The Python, TypeScript, dashboard, and web demonstration paths are research or
application components at different levels of completeness. Their existence
does not raise the communication technology above TRL 3.

## Development discipline

### Operating model

- The project is bootstrap and operated by one founder.
- Work remains digital and lean, with one vertical in active implementation and
  bounded qualifications allowed in parallel.
- Parallel work must respect agent capacity, dependencies, file isolation, and
  scientific gates.
- Physical work is conditional on externally supplied equipment and capacity.

### Evidence policy

Targets for uptime, channel scale, spectral use, hardware, certification, or
regulatory approval become public claims only after direct measurement and,
where applicable, independent or regulatory validation. The roadmap assigns no
fixed delivery dates to candidate verticals.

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
- **Contact:** [guilhermemachado.ceo@hubstry.dev](mailto:guilhermemachado.ceo@hubstry.dev)
- **Repository license:** [Business Source License 1.1](LICENSE), under the
  parameters stated in the license file
- **Copyright:** 2024-2026 Guilherme Gonçalves Machado
