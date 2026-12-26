# Changelog

All notable changes to the Nautam IoT Protocol repository are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).
Version labels identify repository milestones; a merged change does not by
itself prove that a corresponding interface was deployed.

## [Unreleased]

### Security

- Rebuilt `security/`: challenge-response with HMAC-SHA-256, keys derived with
  HKDF (RFC 5869) per device, use, and epoch, single-use challenges, increasing
  message counters, key rotation, and revocation. Rotation and revocation can be
  stored to survive a hub restart. The previous HSL accepted
  repeated responses and the LFSR key generator was predictable; both are gone.
- API: request limits per address, validation errors answered with 400 instead
  of 500, and no internal details in error responses.

### Fixed

- A failed or interrupted ingestion slot can be retried. Readings and run status
  are written in one transaction, and each reading references an existing run.
- Nautam Live shows original and recovered values from the same frame.
- `/latam` no longer opens empty after a period without visits.
- Deployment now fails if the published commit, panel, or public data do not
  match what was released.

### Archived

- The C++ prototype (`src/`) is preserved in the tag `arquivo/cpp-2026-12`. It
  had no tests and reported success on wrongly decoded messages.

### Changed

- Security documents and contacts now describe what is implemented.
- Revised the Streamlit dashboard copy in Portuguese and English. Methodology,
  scope, and pending measurements stay in the technical documentation.
- Replaced all invented values in the web demo and the Streamlit dashboard with
  real public readings from ONS and SMTR. No substitute value is shown when a
  source fails. The emulated channel stays, always labeled as such.
- Removed the random noise sweep from the Nautam Live panel and production job;
  it now runs only as a regression test.

### Removed

- The Raspberry Pi SDK prototype, which could not be imported.
- Dashboard pages for HSL authentication, intrusion detection, and LFSR key
  rotation, which ran on invented inputs. The experimental modules remain.
- Fictional device records and random sensor readings (`server/prisma/seed.ts`).

### Added

- Elo v2 soft receiver (`nautam_elo/v2/receber_suave.py`): same frame, about 1 dB
  or more of extra noise tolerance in three of the emulated channels when the
  receiver knows the current time. Channel tests are in `nautam_elo/canais/`.
- `nautam_kit`: a virtual store in software, with addressed devices, mutual
  authentication, a verifiable audit trail, and SenML output. Example values only.
- `nautam_elo/v2/`: experimental second version of the audio link, kept apart
  from version 1. Same duration and energy, with a longer sync sweep, compact
  data, and single-symbol error correction. Under emulated Gaussian noise at
  -20 dB, it recovers 98.8% of full messages versus 41.2% for version 1.
- Nautam LATAM page (`/latam`, in Portuguese, Spanish, and English): map of 12
  ports, address tree, audio, spectrum, and a receiver that runs in the browser
  and labels partial versus CRC-verified information.
- `nautam_elo/`: audio link with separate transmitter and receiver programs.
  The receiver gets only a WAV file and recovers address, value, time, and
  CRC check, using real weather readings near Latin American ports. The H16
  tree defines hierarchical address intervals; the value tone is interpolated
  inside them. The channel is emulated in software. Under emulated Gaussian
  noise, message recovery is similar to a uniform grid and the value tone is
  less precise.

### Documentation

- Consolidated the public capability surface in English and Portuguese.
- Added English counterparts for the Smart Mobility and Smart Climate technical
  reports.
- Documented the purpose and maturity of GitHub Pages, Next.js/Vercel,
  Streamlit, Nautam Live, Swagger/OpenAPI, the Raspberry Pi SDK prototype, the
  external scientific repository, and the Zenodo publications.
- Aligned the roadmap, dashboards, implementation inventory, and root READMEs
  with the digital proof-of-concept stage, TRL 3.

## [2026-12-13]

### Smart Climate source qualification

- Recorded the Alerta Rio qualification as `HOLD`: the station source is HTML,
  its data license was not confirmed, and the public H3 product cannot reliably
  distinguish an observed zero from missing input.
- Evaluated CEMADEN, INMET, NOAA MADIS, and NOAA ISD in sequence.
- Initially classified CEMADEN and INMET as `NOT TESTED` because the sandbox
  proxy blocked the origin. A later GitHub Codespaces retest reached both
  origins and moved them to technical and legal `HOLD`: observations require a
  token and no applicable data license was located.
- Classified NOAA MADIS as `HOLD` because distribution rights vary by provider
  and suitable Rio de Janeiro precipitation stations were not confirmed.
- Classified NOAA ISD as operational `FAIL` and `HISTÓRICA` because the product
  stopped receiving updates in August 2025.
- Did not add a climate adapter, map, fixture, frame, or operational integration.

### Smart Mobility

- Added the isolated SMTR adapter for bus line 483, with strict schema
  validation, deterministic deduplication, temporal checks, source attribution,
  timeout, pagination limits, and isolated failure handling.
- Added the experimental `mob-483-v0` map with 12 fixed vehicle identities.
- Added a separate HPM-D48 mobility frame. A missing or stale vehicle leaves its
  channel empty; an observed speed of zero remains a valid tone.
- Added reconstruction, recall, precision, clipping, latency, occupancy, and PCM
  reproducibility evidence with real minimized fixtures and identified
  synthetic regression vectors.
- Added the longitudinal SMTR qualification workflow and offline qualifier.
  Infrastructure is implemented; the final seven-day evidence and an approved
  `mob-483-v1` map remain pending.
- Kept mobility opt-in through `LIVE_MOBILIDADE=1`; merged code is not evidence
  that the extension is enabled in a deployed task.

### CI and documentation quality

- Restored the strict markdownlint and C++ quality jobs without disabling their
  checks.
- Fixed real cppcheck and clang-format findings and documented the narrow,
  justified informational suppressions.
- Preserved H16, Omnigrid, server behavior, and existing tests.

## [2026-11-03]

### Digital Nautam Live baseline

- Established the HPM-D48 coherent profile: 48 kHz, 480 samples, 10 ms,
  `f0 = 6 kHz`, 12 integer-bin channels, 16-bit PCM, and a Goertzel receiver.
- Integrated real public observations from AirNow via OpenAQ for Smart Air and
  ONS for Smart Energy.
- Kept the transport channel emulated in software. Radio performance, physical
  interference, range, and energy remain on the validation agenda.
- Corrected H16 to 159 rational ratios and Omnigrid to 318 logical addresses.
- Adopted Business Source License 1.1 for current source-code versions, with the
  change terms defined in [LICENSE](LICENSE).

## [1.0.0] - 2025-10-24

### Added

- Initial C++ proof of concept.
- Initial harmonic-series mathematical model and static channel mapping.
- Product Requirements Document and test-case documents.
- Initial bilingual repository documentation and contribution templates.
- Initial visual Next.js demonstration.

### Historical scope

The initial documents described proposed modulation, omnichannel integration,
security, embedded compatibility, latency, and channel-capacity targets. Those
items were research goals, not validated production capabilities. The current
capability baseline is maintained in [README.md](README.md) and
[ROADMAP.md](ROADMAP.md).

## License history

- Current versions: Business Source License 1.1, as specified in
  [LICENSE](LICENSE).
- Each current version changes to Apache License 2.0 on the change date defined
  for that version.
- Versions published before 2026-11-03 remain under the license under which they
  were published.
- Scientific artifacts retain their own CC BY 4.0 licenses and do not change the
  source-code license.

## Maintenance

Add repository changes under `Unreleased`. Keep measured results separate from
research targets, and do not use a merge as evidence of operational deployment.
