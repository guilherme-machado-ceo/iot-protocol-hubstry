# Nautam Live — experimental urban mobility (NAUTAM-DT-02)

[Português](../pt/nautam-live-mobilidade.md) | **English**

This document is the short specification for the extension. It applies to the
code in `server/src/live/smtr.ts`, `server/src/live/mobilidade.ts`, and the
mobility section of `server/src/live/config.ts`.

## 1. What it is and what it is not

- **It is** an operational digital shadow (a digital copy of the observed
  state) of a bus route in Rio de Janeiro: observed speed from up to 12
  vehicles, transmitted in a separate HPM-D48 logical frame, over an emulated
  channel.
- **It is** the experimental stage of a future digital twin. Therefore, there
  is no predictive model and no actuation on the vehicles.
- **It is not** radio transmission, it does not measure energy, and it is not
  compared with MQTT (Message Queuing Telemetry Transport) in terms of
  efficiency. It also does not change the TRL (Technology Readiness Level).
- The dashboard statement remains unchanged: "simulação de sinal com dados reais;
  energia e interferência em campo não medidas".

## 2. Source

- **Endpoint:** `https://its.mobilidade.rio/v1/geolocalizacao/veiculos`
  (Centralized SMTR API, **beta**)
- **Replaces:** `https://dados.mobilidade.rio/gps/sppo` (discontinued; HTTP 404
  on 13/12/2026)
- **License:** CC BY 4.0
- **Attribution:** Municipal Department of Transportation — SMTR, City Hall of
  Rio de Janeiro — PCRJ
- **Data sheet:**
  <https://www.data.rio/documents/bc16ed45dda5434999ed3e4e9dbee56f>
- **Key:** Not required
- **Gateway limits:** 5 requests/s; timeout from 15 to 30 s; up to 60 s between
  receipt and publication
- **Data sheet caveat:** The API is a proxy for the providers, and PCRJ is not
  liable for accuracy; because it is beta, the format may change without notice

**Speed unit: empirically inferred, not documented.** On 13/12/2026 (route 483,
358 pairs), we compared the reported speed with the speed derived from
successive positions. The result was r ≈ 0,87–0,88 and a mean error of about
6 km/h, consistent with km/h. This uncertainty belongs to **the source**, not
the protocol.

## 3. Adapter (deterministic rules)

1. **Query.** One single UTC minute per execution, with `sistema=sppo`,
   `servico=483`, and `limit=5000`. Pagination follows `next_cursor` for up to
   3 pages. The HTTP limit (`SMTR_TIMEOUT_MS`) is 1,5 s for the entire
   collection, with a single abort signal for all pages. Measured SMTR latency
   ranged from 0,11 to 0,85 s.
2. **Schema.** Validation is strict per record, using Zod (a schema validation
   library). The fields read are `id_veiculo`, `fornecedor`, `servico`,
   `latitude`, `longitude`, `velocidade`, `datetime`, and `datetime_servidor`.
   Extra fields are discarded without being read. An invalid record is rejected
   with reason `esquema`. If the entire envelope is invalid, only the SMTR
   collection fails.
3. **Validity.** Each record undergoes the checks below, in this order:
   - another route: rejected;
   - unreadable timestamp: rejected;
   - future timestamp (more than 10 s ahead of `datetime_servidor` or the
     collection): rejected;
   - outside the municipality: rejected. The test is a rectangle with about
     1 km of margin, performed only in memory;
   - null, non-finite, or negative speed: rejected.
4. **Deduplication.** Each `id_veiculo` produces at most one reading. The record
   with the most recent `datetime` wins. At the same timestamp, the tie-breaking
   order is total:
   1. provider in alphabetical order;
   2. lower speed;
   3. oldest `datetime_servidor`, with null last.

   Records tied on all three criteria produce the same reading. This covers the
   residual tie (same vehicle, same provider, and same timestamp, with different
   values). The rule is a convention so that the result does not depend on
   arrival order; **it does not indicate which record is physically more
   accurate**. A test confirms that the 120 possible orderings of 5 records
   produce the same output. The real fixtures have no residual ties.

5. **Divergence.** When there is more than one record at the same timestamp,
   from the same provider or different providers, the reading stores the
   maximum |Δv| and the number of records (`registrosNoInstante`), and the
   execution counts the divergence if |Δv| > 0. Values are neither combined nor
   averaged.
6. **Isolation.** The adapter never throws an exception: any failure becomes
   `{ ok: false, erro }`. The error message does not include the response body
   because it would contain coordinates.

## 4. Temporality (M04)

- **Metric:** Source latency
  - **Definition:** `datetime_servidor − datetime`
  - **Where it appears:** `latenciaFonteS` (frame)
- **Metric:** Age at ingestion
  - **Definition:** actual collection time − `datetime`
  - **Where it appears:** `idadeIngestaoS` (frame)
- **Metric:** Age at presentation
  - **Definition:** now − `datetime`
  - **Where it appears:** `idadeApresentacaoS` (endpoint) and the "Idade agora"
    column (calculated in the browser)

- **Queried window:** the minute [now − 2 min, now − 1 min). The API filters by
  the minute of arrival at the server and publishes up to 60 s after receipt.
  The current minute is incomplete: we measured 6 records, compared with about
  90 in closed minutes.
- **Deliberate lag:** 2 minutes, ensuring that the queried minute closed at
  least 60 s ago.
- **Staleness threshold:** 240 s of age at ingestion.
  - A fresh reading arrives with 60 to 120 s of age (the age of the minute) plus
    source latency, whose measured p95 was 51 s.
  - Above 240 s, the channel is marked as `antigo` and is not included in the
    frame. The measured maximum was 609 s.
  - Classification uses the vehicle timestamp, never only the queried minute.
- **Future records:** tolerance of 10 s. The largest measured lead in the AVL
  (Automatic Vehicle Location) clock was 8 s.
- **5-minute scheduler:** each execution queries 1 of the 5 minutes in the
  interval. Speed is a point sample per slot, not an average over the interval.
  At the source, the cadence per vehicle and provider is about 30 s (measured
  median). On the dashboard, the effective cadence is 5 minutes. **The
  dashboard does not use "tempo real".**

## 5. Experimental logical frame

- **Engine:** it is the existing HPM-D48 engine, unchanged: 48 kHz, 480 samples,
  f0 of 6 kHz, 12 channels, 16-bit PCM (Pulse-Code Modulation), `ESCALA_PCM`,
  AWGN (Additive White Gaussian Noise) channel at 20 dB, and Goertzel receiver.
  H16 = 159 and Omnigrid = 318 remain unchanged. There is no multiplexing, new
  channel, or new profile.
- **Map `mob-483-v0`** (experimental, not approved):
  - channel i ↔ `MAPA_MOBILIDADE.veiculos[i]`, with 12 fixed IDs in ascending
    order;
  - an absent vehicle leaves the channel empty and does not shift the others;
  - nothing is assigned at runtime;
  - changing the fleet requires a new version through a PR.
- **Map selection:** 10 collections of 1 minute, on 13/12/2026, from 14:25 to
  14:35 UTC (Sunday). The rule is: more minutes with a current observation,
  with ties broken by ID. A total of 21 vehicles were seen, and the 12 selected
  vehicles appeared in all 10 collections. Because there were many ties, the
  choice among vehicles that were always present was ultimately decided by ID.
  **This is not longitudinal qualification** (see section 8).
- **Normalization `velocidade@v1`:**
  - `a = 0,1 + 0,9 × clamp(v/100, 0, 1)`; the range is from 0 to 100 km/h
    (inferred unit);
  - a stopped vehicle produces a = 0,10, above the presence threshold of 0,05;
    an absent vehicle produces no tone. The dashboard never displays absent as
    zero;
  - above 100 km/h, the channel saturates, receives the `saturado` mark, and is
    transmitted with a = 1;
  - inverse: `v̂ = 100 × clamp((â − 0,1)/0,9, 0, 1)`.
- **Errors reported per channel:**
  - `erroProtocolo = |v̂ − clamp(v, 0, 100)|` measures reconstruction;
  - `erroTotal = |v̂ − v|` includes saturation.
- **Reproducibility:** the seed is
  `sementeDe("mobilidade:" + versão do mapa + ":" + slot)`, different from the
  OpenAQ/ONS frame seed. The SHA-256 of the transmitted PCM is recorded in
  `quadro.hashPcmSha256`.

## 6. Reconstruction error derivation (M01)

There are three scales, for N = 480 and SNR (Signal-to-Noise Ratio) of 20 dB
(factor 100), with 12 tones of amplitude 0,55:

1. **Original amplitude.** Aggregate power is P = Σ aᵢ²/2 = 12 × 0,55²/2 =
   1,815. The noise has variance σ² = P/100 = 0,01815, so σ = 0,1347.
2. **Normalized PCM.** The frame is multiplied by `ESCALA_PCM` = 10^(−1/20)/12
   ≈ 0,07427, and the noise is added at that scale: σ_PCM = 0,1347 × 0,07427 ≈
   0,0100.
3. **Recovered amplitude.** The receiver applies the inverse gain â =
   2|X[k]|/(N·ESCALA_PCM). The noise component in phase with the tone has
   standard deviation σ_PCM·√(N/2) in X[k], hence
   σ_a = σ_PCM·√(2/N)/ESCALA_PCM ≈ 0,0087.

For speed, the gain is 100/0,9 ≈ 111 km/h per unit of amplitude:

- theoretical MAE (Mean Absolute Error) = 111 × σ_a × √(2/π) ≈
  **0,77 km/h**;
- theoretical p99 ≈ 111 × 2,576 σ_a ≈ 2,5 km/h.

**Consequences and limits of the model:**

- Noise is calibrated by the power of the entire frame. Therefore, the absolute
  error of each channel depends on the sum of the amplitudes, not on the
  amplitude of the channel itself. Frames with many stopped buses (a = 0,10)
  have lower error, and low-value channels have greater relative error.
- The value of 0,77 km/h is an analytical hypothesis, conditional on AWGN,
  amplitudes equal to 0,55, 12 occupied channels, and a high-SNR approximation.
  Experimental verification is in section 7.
- Saturation: above 100 km/h, total error grows without bound and is reported
  separately.
- Clipping: the transmitted PCM does not clip by construction, because the peak
  is at −1 dBFS with all 12 channels at maximum. Clipping at the receiver, after
  noise, is measured in `clippingRx`.
- Absent channels: they are included in recall and precision, but not in MAE.

## 7. Implementation evidence (13/12/2026)

- **Measurement:** σ_a, synthetic vector 12 × 0,55, 2.000 frames
  - **Nature:** Synthetic + emulated channel
  - **Result:** 0,008724 (theoretical 0,008696)
  - **Target:** ±10%
  - **Classification:** PASS
- **Measurement:** Speed MAE, same vector
  - **Nature:** Synthetic + emulated channel
  - **Result:** 0,7745 km/h (theoretical 0,7710)
  - **Target:** ±10%
  - **Classification:** PASS
- **Measurement:** Recall, 3 real fixtures × 200 realizations = 600 frames
  - **Nature:** Real + emulated channel
  - **Result:** 1,000 (7.200 of 7.200)
  - **Target:** ≥ 99%
  - **Classification:** PASS
- **Measurement:** Precision, same as above
  - **Nature:** Real + emulated channel
  - **Result:** 1,000 (0 false positives)
  - **Target:** ≥ 99%
  - **Classification:** PASS
- **Measurement:** Amplitude MAE, same as above
  - **Nature:** Real + emulated channel
  - **Result:** 0,00414
  - **Target:** ≤ 0,01
  - **Classification:** PASS
- **Measurement:** Speed MAE, same as above
  - **Nature:** Real + emulated channel
  - **Result:** 0,383 km/h (inferred unit)
  - **Target:** ≤ 1 km/h
  - **Classification:** PASS
- **Measurement:** Speed error p99, same as above
  - **Nature:** Real + emulated channel
  - **Result:** 1,485 km/h (maximum 2,17)
  - **Target:** ≤ 3 km/h
  - **Classification:** PASS
- **Measurement:** Transmission clipping, same as above
  - **Nature:** Digital
  - **Result:** 0
  - **Target:** 0
  - **Classification:** PASS
- **Measurement:** Frame latency, p95 (Codespaces)
  - **Nature:** Digital
  - **Result:** 6,9 ms (p50 4,0; maximum 15,1)
  - **Target:** ≤ 20 ms
  - **Classification:** PASS
- **Measurement:** Integrity (PCM SHA-256)
  - **Nature:** Digital
  - **Result:** 1 hash per set of readings; identical across executions
  - **Target:** Reproducible
  - **Classification:** PASS
- **Measurement:** Incremental job duration (automated test; job with mobility
  minus job without it, maximum of 3 repetitions)
  - **Nature:** Digital, with simulated sources
  - **Result:** SMTR ok: +20 ms; unavailable: +16 ms; slow (exhausts the 1,5 s
    HTTP timeout): +1.550 ms
  - **Target:** < 2 s in all three cases
  - **Classification:** PASS
- **Measurement:** Job duration with real sources (local, before R01)
  - **Nature:** Digital + real sources
  - **Result:** Median from 727 to 874 ms with mobility, compared with 700 to
    977 ms without it
  - **Target:** Reference
  - **Classification:** —
- **Measurement:** Longitudinal coverage and stability
  - **Nature:** Real
  - **Result:** Not measured
  - **Target:** Median ≥ 8 of 12 channels over 7 days
  - **Classification:** PENDING

**Controlled occupancy (R03).** Deterministic synthetic vectors, separate from
the experiment with real fixtures, with 40 frames per pattern at 20 dB. Channel
positions and speeds are fixed, including 0 km/h (amplitude at the floor).

- **Occupied channels:** 1
  - **TP:** 40
  - **FP:** 0
  - **FN:** 0
  - **Recall:** 100%
  - **Precision:** 100%
  - **MAE (km/h):** 0,19
  - **Maximum (km/h):** 0,48
- **Occupied channels:** 3
  - **TP:** 120
  - **FP:** 0
  - **FN:** 0
  - **Recall:** 100%
  - **Precision:** 100%
  - **MAE (km/h):** 0,31
  - **Maximum (km/h):** 1,37
- **Occupied channels:** 6
  - **TP:** 240
  - **FP:** 0
  - **FN:** 0
  - **Recall:** 100%
  - **Precision:** 100%
  - **MAE (km/h):** 0,48
  - **Maximum (km/h):** 1,71
- **Occupied channels:** 9
  - **TP:** 360
  - **FP:** 0
  - **FN:** 0
  - **Recall:** 100%
  - **Precision:** 100%
  - **MAE (km/h):** 0,61
  - **Maximum (km/h):** 2,98
- **Occupied channels:** 12
  - **TP:** 480
  - **FP:** 0
  - **FN:** 0
  - **Recall:** 100%
  - **Precision:** 100%
  - **MAE (km/h):** 0,70
  - **Maximum (km/h):** 3,18

TP means true positives, FP false positives, and FN false negatives. An absent
channel never produced a detection or reconstructed value. Error increases with
occupancy because noise is calibrated by the power of the entire frame (section
6). With 12 channels, including 85 and 100 km/h, the isolated maximum error
exceeded 3 km/h. The p99 target ≤ 3 km/h was defined for the real fixtures and
is met there (1,49 km/h), but the result indicates that faster routes may come
close to this limit.

The real MAE (0,38 km/h) was below the theoretical value (0,77 km/h) because the
route's median speed is low (amplitudes near 0,1 to 0,3), which reduces frame
power and, with it, absolute noise. This is consistent with section 6 and
**does not** allow generalization to faster routes.

## 8. Longitudinal qualification (M07; NAUTAM-DT-03 protocol)

**Block collection (December 2026).** In the first round (T0 =
`2026-12-15T12:00:00Z`), the GitHub Actions scheduler delivered 29 of 672 nominal
collections. Each run now covers **22 slots of 15 minutes** (5h30), retries an
unusable reading once, and records source URL, license, attribution, and the
SHA-256 of the response. Nothing is filled in. Without T0, or outside
[T0, T0+168h), a run does not read the source. Manual runs with `acao=coletar`
count toward the sample; `acao=amostra` does not. The acceptance criteria are
unchanged, and the cron rules below describe the first round. The slot, the actual
time, and the queried minute must fall in the same window. The fleet is frozen after
T0+78h, and validation only uses that frozen map.

**Priority option:** the `.github/workflows/qualificacao-smtr.yml` workflow.

- It is read-only, uses no secrets, performs no deployment, and does not touch
  AWS (Amazon Web Services) or GCP (Google Cloud Platform). Its only permission
  is `contents: read`.
- Each execution that collects data stores an aggregated summary without
  coordinates as an artifact, with a retention period of 30 days.
- **The cron is active** (`7,22,37,52 * * * *`, nominally every 15 minutes), but
  it only collects within the 7-day window described below.

### 8.1 Temporal protocol

- **T0:** a full UTC (Coordinated Universal Time) hour, set by the founder
  **after** the first scheduled execution, in the repository variable
  `QUALIFICACAO_SMTR_T0` (not a secret). Example: the first scheduled execution
  runs at 15:2x UTC; T0 = `2026-12-13T16:00:00Z` or the following UTC midnight.
- **T0 is immutable.** Each artifact records the current T0; executions with a
  different T0 are discarded from the analysis (`outroT0`). Changing T0
  restarts the protocol.
- **Non-overlapping windows:** selection = [T0, T0+72h); validation =
  [T0+72h, T0+168h).
- **Time limit:** without T0, before T0, or from T0+168h onward, the scheduled
  execution ends **without collecting and without an artifact**. The reason
  appears in the job summary: `t0_nao_definido`, `t0_invalido`, `antes_de_t0`,
  or `qualificacao_encerrada`. There is no indefinite collection.
- **Nominal expectation (not guaranteed):** 96 executions per day; 288 slots in
  selection; 384 in validation; 672 over 7 days.

### 8.2 Traceability of each execution (`execucao.json`)

- `inicio`: UTC timestamp captured in the first job step, **before** collection.
- `slotNominal`: **estimate** of the cron time to which the execution belongs.
  It is the most recent slot (minute 7, 22, 37, or 52) not later than `inicio`.
  The `slotNominalOrigem` field has the value `estimativa_pelo_inicio`.
- `atrasoEstimadoS`: `inicio − slotNominal`. It is the delay between the job
  start and the estimated slot, **not** an exact measurement of scheduler
  delay.
- `instantesColeta`: `coletadoEm` from each queried minute.
- `termino`: UTC timestamp after collection, before artifact upload.
- `evento`, `tentativa`, `runId`, `cron`, `t0`, and `janela`: execution origin
  (scheduled or manual), retry, current T0, and window.

**Temporal attribution limitation:** GitHub does not provide the nominal time of
each execution, and the method does not use additional permissions or
infrastructure. Delays longer than 15 minutes **cannot be identified
unambiguously**: the execution falls into the next slot, which then appears to
be on time, while the original slot appears absent (or the next one appears as
a duplicate). Delay metrics are estimates and must be interpreted as such.

### 8.3 Collection quality and coverage

Each collection receives exactly one classification, in this order:

1. **API unavailable** (`indisponiveis`): network error, timeout, or HTTP error.
2. **Invalid response** (`respostasInvalidas`): envelope without a `data` list,
   invalid `next_cursor`, or unreadable JSON.
3. **Incomplete pagination** (`paginacaoIncompleta`): a `next_cursor` still
   existed after the 3-page limit.
4. **No vehicles** (`semVeiculos`): empty response or no valid record after the
   adapter rules.
5. **No current telemetry** (`semTelemetriaAtual`): there are vehicles, but all
   are older than 240 s.
6. **Usable**: none of the cases above. Only these collections enter selection
   and validation.

In the analysis, by window:

- **Covered slot:** the first scheduled execution, attempt 1, with the current
  T0.
- **Absent:** nominal slot without a covered execution.
- **Slot with data:** covered slot with usable collection. Absent slots and the
  five classes above are counted separately and added together as "sem dado".
- **Delayed (estimated):** covered slot with `atrasoEstimadoS` above 300 s.
- **Not counted as a slot:** manual executions (`workflow_dispatch`, such as the
  smoke test), retries (`run_attempt > 1`), duplicates in the same slot, and
  executions with another T0. They are only counted.

### 8.4 Selection, freezing, and validation

1. **Download the artifacts** in Codespaces, after T0+72h for selection and
   T0+168h for validation:

   ```bash
   R=guilherme-machado-ceo/iot-protocol-hubstry
   mkdir -p artefatos
   gh run list -R "$R" -w qualificacao-smtr.yml -L 1000 \
     --json databaseId,conclusion \
     -q '.[] | select(.conclusion=="success") | .databaseId' |
     while read -r id; do
       gh run download "$id" -R "$R" -D "artefatos/$id" 2>/dev/null || true
     done
   ```

   Executions without an artifact (those that did not collect data) are
   ignored.

2. **Selection (first window only):**

   ```bash
   python3 -I deploy/live/qualificar_smtr.py selecionar \
     --entrada artefatos --t0 <T0> --saida selecao.json
   ```

   It refuses to run before T0+72h, reads only selection slots, and **never
   overwrites** `selecao.json`. The file contains the map, `mapaSha256`, window
   coverage, and `frotaHomologavel`. Record the `mapaSha256` (for example, in a
   PR comment) before validation.

3. **Validation (second window only):**

   ```bash
   python3 -I deploy/live/qualificar_smtr.py validar \
     --entrada artefatos --selecao selecao.json
   ```

   It reads the frozen map, verifies the hash, and does not change the
   selection. Before T0+168h, the result is `PARCIAL`.

4. **Acceptance criteria** (all mandatory for `PASS`):
   - **fleet:** exactly 12 distinct identities in the frozen map;
   - **validation coverage:** slots without data (absent, unavailable, invalid
     responses, incomplete pagination, no vehicles, and no current telemetry)
     below 10% of the nominal 384;
   - **selection coverage:** the same rule over the nominal 288;
   - **channels:** a median of at least 8 of the 12 channels with a current
     observation in validation collections from 6h to 22h (Brasília time);
   - **freshness:** p95 age at ingestion of observations from the 12 vehicles in
     the map, during validation, no greater than 240 s.
   - **Route 483 exclusively:** cannot be verified by this collection (the query
     already filters `servico=483`); the report marks `ok: null`, and the
     criterion is not included in the result.

5. **Result:** `PASS` only if all mandatory criteria are met. If any mandatory
   metric is absent, the result is `INCONCLUSIVO`, never `PASS`. If any
   criterion fails, `FAIL`, with evidence. With `PASS`, the `mob-483-v1` map is
   created in its own PR.

**Freshness limit (provisional).** The preliminary target of 120 s for age p95
was revised. It is incompatible with the deliberate collection lag (section 4):
the queried minute is already 60 to 120 s old when it is read, and source
latency adds a measured p95 of 51 s. The adopted limit is 240 s, the same
staleness threshold as the SMTR adapter. It must be reviewed using the
validation data.

### 8.5 Verification of the first scheduled execution

1. In Actions → "Qualificação SMTR (só leitura)", the first execution with the
   `schedule` event appears within about 15 to 30 minutes after the merge.
2. Without `QUALIFICACAO_SMTR_T0`, it finishes successfully, without an
   artifact, and the summary shows `coletar=false` and
   `motivo=t0_nao_definido`. This proves that cron is active.
3. Set T0 (a full UTC hour later than that execution):

   ```bash
   gh variable set QUALIFICACAO_SMTR_T0 \
     -R guilherme-machado-ceo/iot-protocol-hubstry --body 2026-12-14T00:00:00Z
   ```

4. The first execution from T0 onward must show `janela=selecao` and generate
   the `qualificacao-smtr-<run>-1` artifact, with `execucao.json`
   (`slotNominal`, `inicio`, `instantesColeta`, and `termino`) and a
   `coleta-*.json` file without coordinates.

### 8.6 Permanent deactivation

After T0+168h, scheduled executions no longer collect data, but they continue to
run every 15 minutes. To stop them:

1. **Immediately:**
   `gh workflow disable qualificacao-smtr.yml -R guilherme-machado-ceo/iot-protocol-hubstry`.
2. **Permanently:** a PR that removes (or comments out) the workflow's
   `schedule` block.
3. **Optional:** delete the `QUALIFICACAO_SMTR_T0` variable
   (`gh variable delete`). Without T0, no scheduled execution collects data.

The workflow has no write permission or automation to modify itself;
deactivation is always performed by a person.

**GitHub Actions limitations:**

- Scheduled runs may be delayed or dropped during high-load periods.
- Scheduled workflows in public repositories are disabled after 60 days without
  activity.
- The nominal frequency (15 min) is not the effective frequency; `selecionar`
  and `validar` measure the effective frequency.
- Standard runners are free for public repositories under GitHub's current
  terms.

**Comparison with AWS Scheduler:**

- **Criterion:** Incremental cost
  - **GitHub Actions (priority):** US$ 0 on AWS
  - **Existing scheduler (`nautam-live` job):** About US$ 0 (already runs every
    5 min)
- **Criterion:** Fleet selection
  - **GitHub Actions (priority):** Yes: sees all vehicles on the route (only IDs
    and ages)
  - **Existing scheduler (`nautam-live` job):** No: for minimization, it records
    only the 12 vehicles in the map and the route count
- **Criterion:** Map validation
  - **GitHub Actions (priority):** Yes
  - **Existing scheduler (`nautam-live` job):** Yes, after deployment (presence
    and age per channel in `mobilityFrame`)
- **Criterion:** Depends on deployment
  - **GitHub Actions (priority):** No
  - **Existing scheduler (`nautam-live` job):** Yes, and on
    `LIVE_MOBILIDADE=1` (founder's decision)
- **Criterion:** Operational risk
  - **GitHub Actions (priority):** None in production
  - **Existing scheduler (`nautam-live` job):** None for OpenAQ/ONS (isolated);
    only an extra read from the source

## 9. Persistence, minimization, and retention

- **Observations:** stored in `LiveObservation`, with `provider = 'smtr'`,
  `stationRef = id_veiculo`, `sensorRef = smtr:<id>:velocidade`, and
  `unit = km/h`. **Only the 12 vehicles in the map** are stored.
- **Frame:** stored in `LiveRun.mobilityFrame`, a nullable JSONB column created
  by the additive migration `20261213150000_live_mobilidade`.
- **New observation count:** `newObservations` continues to count only
  OpenAQ/ONS. Run status and health indicators do not depend on SMTR.
- **Coordinates:** used only in memory for the municipality check. They are not
  persisted, do not go into logs, do not appear in the endpoint or dashboard,
  and the dashboard has no map. Tests verify this.
- **Fixtures:** coordinates truncated to 3 decimal places (see
  `server/tests/fixtures/smtr/README.md`), a decision made independently of
  whether the license permits redistribution.
- **30-day retention:** runs within the job, once per hour (full-hour slot). It
  deletes `LiveObservation` with `provider = 'smtr'` and sets
  `LiveRun.mobilityFrame` to null for slots older than 30 days. It does not
  touch OpenAQ, ONS, or the other `LiveRun` columns. It was tested in an
  isolated PostgreSQL database (CI and a disposable local database).
  - **R05:** starts together with collection and **does not depend on the flag
    or on SMTR success**. It runs with mobility disabled, to purge data from
    when mobility was enabled, and when the source is down or slow.
  - A retention error is recorded in `retencaoMobilidade` in the job summary
    and does not change run status.
- **Activation (opt-in, R02):** only `LIVE_MOBILIDADE=1` enables mobility.
  Without the variable, with `0`, or with any other value, mobility remains
  disabled: the job does not query SMTR and does not store `mobilityFrame`. The
  production task definition does not define the variable, so **after a
  deployment, the extension remains disabled** until you enable it by your own
  decision.

## 10. Incremental monthly cost (AWS)

- **ECS Fargate (0,25 vCPU, 0,5 GB):** SMTR runs in parallel; +0,02 s typical
  and at most +1,55 s (slow source) per execution × 288 per day, about 0,4 to
  1,5 task-hours per month: less than US$ 0,05
- **Inbound traffic:** About 55 KB per execution without compression,
  approximately 0,5 GB per month; inbound traffic is not charged: US$ 0
- **RDS (storage):** About 104 thousand rows (approximately 50 MB) plus 8.640
  frames × 3,3 KB (approximately 28 MB) over 30 days, within the already
  allocated volume: US$ 0
- **CloudWatch Logs:** About 200 additional bytes per execution: less than
  US$ 0,01
- **GitHub Actions (qualification):** Outside AWS; free in a public repository
- **Total:** **Less than US$ 0,10 per month** (reference: less than US$ 10)
