# NAUTAM-DT-04 — Smart Climate

[Português](../pt/nautam-live-clima.md) | **English**

## 1. Executive status

**Decision: HOLD.**

The Sistema Alerta Rio source did not meet the qualification criteria on
13/12/2026. The physical series by station is obtained by the City Government
itself from an HTML page whose URL is kept as a secret. No documented public
Application Programming Interface (API) was found for these observations, nor
was an explicit license applicable to the dataset.

The Dados Rio API has declared public routes for precipitation. However, they
deliver a derived spatial product in H3 cells, not the original measurement by
station. The published calculation may also convert a complete absence of
measurements into 0 mm. This semantic does not distinguish zero rainfall from a
missing observation.

Consequently, this sprint does not create:

- an adapter;
- a `climate-rio-v0` map;
- fixtures;
- a climate frame;
- reconstruction tests;
- integration with Nautam Live.

This interruption follows criterion A1. No scraping was performed, and no
substitute source was silently integrated.

## 2. Scope and method

The survey began at
`main@e1a941ff131d43e64c5e3a4d29015230058f0658`, after PR #69 was merged,
as requested. During execution, PR #68 was incorporated into `main`. Before the
commit for this delivery, the branch was fast-forwarded to
`main@53450f2e32a8ac298121aa4b7646b95affd18a9b`, without modifying the content
from PR #68.

The following were examined:

- the OpenAQ, ONS, and SMTR adapters;
- the HPM-D48 engine;
- the isolated mobility frame;
- the official repositories of the City Government of Rio de Janeiro;
- the routes and queries published by the Dados Rio API;
- the public metadata for the rainfall dataset;
- three minimized HTTP requests, without downloading data.

The HTTP requests attempted only:

```text
BASE https://api.dados.rio
GET $BASE/docs/
GET $BASE/v2/clima_pluviometro/precipitacao_15min/
GET $BASE/v2/clima_pluviometro/ultima_atualizacao_precipitacao_15min/
```

All three were blocked by the session access layer with tunnel error 403. The
block occurred before a confirmed response from the origin. Therefore, this
document does not claim HTTP 200, operational availability, or live observed
content.

The existence and declarative contract of the routes were confirmed in the City
Government's official code. Source content was summarized and rephrased to
respect its licensing conditions.

## 3. Nautam architecture survey

### 3.1. OpenAQ

The OpenAQ adapter validates each response with Zod, injects `fetch`, enforces a
timeout, and fails in isolation by location. A station is included only when it
is fixed, is a monitor, and has a current license that permits commercial use
and redistribution.

This pattern establishes that technical access does not replace an explicit
license.

### 3.2. ONS

The Operador Nacional do Sistema Elétrico (ONS) adapter reads only the tail of a
public file, validates unit and instant, and retains license and attribution in
each observation. Collection uses HTTP Range to reduce volume.

This pattern establishes minimization and provenance by observation.

### 3.3. SMTR

The Secretaria Municipal de Transportes (SMTR) adapter is the closest reference
for an isolated vertical. It has:

- a strict schema;
- deterministic deduplication;
- handling for invalid, future, and old instants;
- a single timeout for collection;
- a page limit;
- failure represented as a result, without a propagated exception;
- distinction between a zero value, absence, and a source error.

The mobility frame keeps a fixed map, its own seed, and a separate channel. A
missing vehicle does not shift the other channels.

### 3.4. HPM-D48

The eventual climate vertical will reuse, without modification:

- H16 with 159 ratios;
- Omnigrid with 318 addresses;
- the HPM-D48 profile;
- 48 kHz and 480 samples per frame;
- a fundamental frequency of 6 kHz;
- 12 channels in integer bins;
- 16-bit PCM;
- a Goertzel receiver;
- an emulated channel with additive white Gaussian noise at 20 dB.

None of these components was modified in this sprint.

## 4. Sistema Alerta Rio qualification

### 4.1. Original source by station

The official `prefeitura-rio/pipelines` pipeline contains the rainfall ingestion
task. The task:

1. retrieves the `alertario_api` secret from the internal vault;
2. reads its `url` key;
3. makes an HTTP request;
4. interprets the body as HTML with BeautifulSoup;
5. extracts tables with `pandas.read_html`.

The page URL is not published in the code. The known access is HTML, not a
documented public API. Under A1, Nautam must not copy this process or scrape the
page.

The pipeline transforms the `N°` column into `id_estacao`. This detail confirms
the existence of identifiers at the origin, but it does not provide a public,
stable, and licensed list from which to compose a map.

### 4.2. Source fields and windows

The official pipeline maps the following windows:

- 5, 10, 15, and 30 minutes;
- 1, 2, 3, 4, 6, 12, 24, and 96 hours;
- monthly accumulated value.

The values `ND` and `-` are converted to null. On the legacy path, negative
values are also converted to null.

The source task is scheduled every two minutes. This does not prove that the
stations produce a new observation at the same frequency.

### 4.3. Station network

The official Plataforma Clima describes 33 telemetry stations:

- 26 rainfall stations;
- 5 weather stations measuring rainfall, temperature, and humidity;
- 2 complete stations, which also measure wind and pressure.

The official metadata describes `id_estacao`, name, address, status,
coordinates, elevation, and operation start date. The declared update frequency
for this metadata is annual.

No current, public, and licensed response was found that would make it possible
to measure:

- availability by station;
- identifier stability;
- territorial diversity actually observed;
- actual reading frequency;
- latency by station.

### 4.4. History

The metadata for the `taxa_precipitacao_alertario` model declares:

- coverage from 1997 to the current date;
- records every 15 minutes;
- accumulated values for 15 minutes and 1, 4, 24, and 96 hours.

The same metadata declares the update frequency as “Nunca”, although the
operational pipeline is scheduled. This inconsistency prevents treating the
catalog as evidence of current availability.

A public historical endpoint that accepts a date range without authentication
and has an explicit redistribution license was not confirmed.

## 5. Derived Dados Rio API

### 5.1. Declared routes

The official `prefeitura-rio/api-dados-rio` repository declares routes for:

- 15, 30, 60, and 120 minutes;
- 3, 6, 12, 24, and 96 hours;
- the latest update for each window.

The candidate 15-minute route is:

`https://api.dados.rio/v2/clima_pluviometro/precipitacao_15min/`

The declared official documentation is:

`https://api.dados.rio/docs/`

The published configuration permits anonymous reads and limits anonymous
clients to 60 requests per minute. This limit is a technical configuration, not
a service-level agreement.

### 5.2. Nature of the product

The documented response contains precipitation in millimeters by H3 cell, with
neighborhood, status, and color. The identifier is `id_h3`, not `id_estacao`.

The official query uses the latest reading from each station within the last 30
minutes and selects the 15-minute accumulated value. It then:

1. calculates the distance between each resolution 8 H3 cell and the stations;
2. weights precipitation by the inverse distance raised to the fifth power;
3. aggregates the result by cell;
4. rounds to two decimal places;
5. classifies the intensity.

The query comment mentions the three nearest stations. However, the
`ranking < 4` filter is commented out. The published code does not limit the
calculation to three stations.

Therefore, this endpoint represents a derived spatial interpolation. It does
not meet the goal of mapping real physical sensors to fixed channels.

### 5.3. Update and cache

The official code contains distinct mechanisms, without demonstrating a single
operational cadence:

- collection from the source page is scheduled every two minutes;
- ingestion may trigger an update of the derived product when it finds new
  data;
- there is a scheduling definition for the product every 15 minutes, but its
  association with the flow is commented out in the examined commit;
- Swagger declares a five-minute cache, but the published Redis write does not
  demonstrate expiration within that period.

None of these elements constitutes an SLA. The initial hypothesis of an update
approximately every five minutes was not confirmed as the frequency of the
physical observations or of the served product.

### 5.4. Absence and zero value

The query removes null measurements from the interpolation numerator. However,
the denominator sums the inverse-distance weights raised to the fifth power
even for stations preserved by the `LEFT JOIN` without a measurement. Partial
absence can therefore reduce the result. When the aggregate is null, `COALESCE`
returns 0 and the status becomes “sem chuva”.

Thus, 0 mm may mean:

- a physical observation of zero precipitation;
- a zero interpolated result;
- complete absence converted to zero.

The published contract has no unambiguous indicator that separates these three
cases. This violates the requirement to distinguish zero precipitation from a
missing sensor.

### 5.5. Availability and latency

The API returns error 500 when the Redis cache is missing, empty, or invalid. No
public SLA, delay limit, or availability guarantee was found.

This sprint's request did not reach the origin because of the tunnel block.
There is no first-party measurement of latency, availability, or data age.

## 6. License and terms of use

Swagger identifies “GPLv3”, and the API repository uses GNU General Public
License v3.0 (GPLv3). This license covers the published software.

The pipelines repository contains code under GPLv3 and code subject to an
End-User License Agreement (EULA). Proprietary files must be identified by a
header.

No license specific to the rainfall dataset was found that confirms:

- commercial reuse;
- redistribution of the observations;
- publication of minimized fixtures;
- required attribution;
- permitted retention period.

The City Government's general presentation of “dados abertos” does not replace
a license applicable to the dataset. Swagger's `terms_of_service` field is
empty.

**Operational legal conclusion:** public access and GPLv3 for the code do not,
by themselves, grant a license to redistribute the weather data.

## 7. A1 decision

A1 determines that a source available only as HTML, without an API or dataset
with an explicit license, must not be scraped.

The conditions found are exactly these:

- origin by station in HTML;
- origin URL kept as a secret;
- no public API by `id_estacao` confirmed;
- no explicit data license;
- alternative public endpoint with derived H3 data and an ambiguous zero.

**Result: HOLD for the dependent implementation.**

## 8. `climate-rio-v0` map

The map was not created. Selecting up to 12 stations would require real evidence
about:

- stable IDs;
- operational status;
- observation availability and age;
- territorial distribution;
- a common accumulation window;
- use and redistribution license.

This evidence is not available through a qualified endpoint. Using H3 cells as
if they were stations would conceal the derived nature of the data.

When the source is cleared, the map must keep fixed identity and channels. A
missing station will leave its channel empty; observed precipitation of 0 mm
will generate a tone at the amplitude floor.

## 9. Normalization — A2

Precipitation is asymmetric: zeros are frequent, and extremes are rare. A
linear scale may devote little resolution to light rainfall. Nonlinear
compression increases resolution in this region, but it magnifies the physical
error near the upper limit when the inverse is applied.

Consider `p` as precipitation, `Pmax` as the declared maximum range, and:

```text
x = clamp(p / Pmax, 0, 1)
a = 0,1 + 0,9 × f(x)
```

The reversible candidates are:

```text
Linear:       f(x) = x                  e x = f
Raiz:         f(x) = sqrt(x)            e x = f²
Logarítmica:  f(x) = log1p(kx)/log1p(k)
e inversa:    x = expm1(f log1p(k))/k
```

Neither `Pmax` nor parameter `k` was selected. Metrics in millimeters were also
not produced for light, moderate, or heavy rainfall. Doing so would require an
invented range or unlicensed fixtures, contrary to M01 and A1.

The mandatory numerical comparison remains blocked by the HOLD. To remove it,
the qualification must provide:

1. the observed range and extremes by station;
2. a single accumulation window;
3. licensed real fixtures;
4. intensity classes applicable to observations by station;
5. error in millimeters at 20 dB for linear, square root, and, if applicable,
   logarithmic mappings.

The future choice must minimize physical error in the light, moderate, and
heavy rainfall classes without concealing saturation. Protocol reconstruction
error will be separated from rain gauge metrological uncertainty and source
interpolation.

## 10. Fixtures and weather regime — A3

No fixture was created. The session did not receive live observations and
cannot declare a no-rain, light-rain, or intense-event regime.

The fixtures' weather regime is therefore **indeterminate**. There is no real or
synthetic non-null value in this delivery.

After the source is cleared, each fixture must record:

- the instant and queried window;
- the observed regime;
- present and missing stations;
- license and attribution;
- minimization transformation;
- an explicit declaration when the period has no rainfall.

Vectors with unobserved rainfall will be identified as synthetic and used only
for intensity and saturation regression.

## 11. Accumulation window — A4

No window was adopted in the map because the map does not exist.

The 15-minute window is the initial candidate only because:

- the official historical model describes it;
- the derived API publishes this window;
- the official query uses it in the H3 product.

It is not approved for Nautam. Before selection, it is necessary to confirm
whether the value by station represents a rolling window, closed blocks, or
another accumulation rule.

A future version will not mix 5-, 15-, or 60-minute windows in the same map. All
12 channels will use the same window and the same unit.

## 12. M03 — Experimental adapter

**Status: blocked.**

No adapter was created. This avoids coding against HTML, a derived endpoint, or
an unknown license.

If the HOLD is removed, the adapter will reside in its own file and must
contain:

- a strict schema;
- deduplication by station and instant;
- total ordering for ties;
- rejection of future values;
- marking of old values;
- timeout and response limit;
- failure isolation;
- attribution and license by observation;
- distinct states for zero, absence, null, and error.

The adapter will not be connected to `server/src/live/ingestao.ts` at this
stage.

## 13. M04 — Harmonic frame

**Status: blocked.**

The future frame will be separate and will reuse only HPM-D48 primitives. It
will have:

- up to 12 fixed channels;
- its own seed namespace;
- reproducible PCM and SHA-256 hash;
- a Goertzel receiver;
- a saturation state;
- protocol error against the representable value;
- total error against the original observation;
- an emulated-channel declaration.

There will be no claim of radio transmission, energy, range, or physical
validation.

## 14. M05 — Experimental validation

**Status: blocked.**

Without a qualified source, map, normalization, or fixture, there are no results
for:

- recall and precision;
- mean absolute amplitude error;
- mean absolute error in millimeters;
- error percentile 99;
- clipping;
- computational latency;
- partial or full occupancy;
- linear, square root, and logarithmic comparison.

No Monte Carlo was executed. No synthetic result is presented as physical.

The acceptance criteria will be frozen only after qualification. They will not
constitute operational certification.

## 15. Future integration, not implemented

After the HOLD is removed, the implementation must use its own files, for
example:

```text
server/src/live/alertario.ts
server/src/live/clima-config.ts
server/src/live/clima-tipos.ts
server/src/live/clima.ts
server/tests/fixtures/clima/README.md
server/tests/fixtures/clima/*.json
server/tests/unit/live-clima-adaptador.test.ts
server/tests/unit/live-clima.test.ts
```

Subsequent operational integration will require separate deliberation for:

- the main ingestion job;
- endpoint and dashboard;
- persistence and retention;
- schema and migration;
- activation flag;
- source monitoring.

None of these dependencies was modified in this sprint.

## 16. Incremental costs

The monthly incremental cost on Amazon Web Services (AWS) is **US$ 0**. This
delivery performs only a survey and documentation in the repository.

There was no deployment, database, storage, cron, GPU, production traffic, or
new infrastructure.

## 17. Official alternatives, without implementation

### 17.1. Dados Rio

Official sources for future deliberation:

- Dados Rio API: `https://api.dados.rio/docs/`;
- rainfall visualization on the Dados Rio portal;
- [API repository](https://github.com/prefeitura-rio/api-dados-rio);
- [queries repository](https://github.com/prefeitura-rio/queries-datario);
- [pipelines repository](https://github.com/prefeitura-rio/pipelines).

The H3 API can be considered only if the vertical explicitly accepts a derived
spatial product and if the City Government confirms the license and absence
semantics.

### 17.2. INMET

The Instituto Nacional de Meteorologia (INMET) maintains official automatic
station services, an API, and the Banco de Dados Meteorológicos para Ensino e
Pesquisa (BDMEP).

- INMET portal: `https://portal.inmet.gov.br/`;
- INMET services: `https://portal.inmet.gov.br/servicos/`.

INMET was not implemented. It requires its own qualification of the endpoint,
authentication, quota, unit, window, and dataset license.

## 18. Traceability matrix

- **M00 — survey:** completed. OpenAQ, ONS, SMTR, mobility, and HPM-D48 were
  surveyed. NAUTAM-DEBT-01 corrections were preserved.
- **M01 — source:** completed with a HOLD result. The HTML origin, derived API,
  and insufficient license were documented.
- **M02 — map:** blocked. No station was selected without evidence.
- **M03 — adapter:** blocked. No scraping or source substitution.
- **M04 — frame:** blocked. H16, Omnigrid, and HPM-D48 remain intact.
- **M05 — tests:** blocked. No fixture or result was invented.
- **M06 — specification:** completed in this document.
- **A1 — HTML/license:** applied. HOLD without scraping.
- **A2 — asymmetry:** candidate functions compared analytically; numerical
  comparison in millimeters blocked by the lack of a qualified range and
  fixtures.
- **A3 — regime:** indeterminate; no fixture was collected.
- **A4 — accumulated value:** no window adopted; 15 minutes remains an
  unapproved candidate.
- **Isolation:** no file from PR #68, ingestion, H16, Omnigrid, workflow, or
  mathematical research was modified.

## 19. Conditions for removing the HOLD

Implementation may begin only when there is official evidence for all the items
below:

1. a public, documented endpoint by station;
2. a dataset license permitting the intended use and minimized fixtures;
3. a stable list of IDs and station statuses;
4. unambiguous unit and semantics for the selected window;
5. distinction between 0 mm, null, absence, and error;
6. enough history or a sufficient window to measure availability and extremes;
7. request limit and authentication;
8. a real response accessible in the sandbox;
9. mandatory attribution;
10. human approval for `climate-rio-v0` and its range.

## 20. Official evidence

The evidence was consulted at the commits below:

- `prefeitura-rio/api-dados-rio`
  `6286bab9e1306948edaa4fa92d171f41b615d874`;
- `prefeitura-rio/pipelines`
  `79cf1264eaae19296b7421a87be90e60136abcaa`;
- `prefeitura-rio/queries-datario`
  `0b6b9caf52a23f3aca11e120bf3c8fc383420c9b`;
- `prefeitura-rio/plataforma-clima`
  `5cc64b1703494e6874fe259e4e0d8740ce9d8a26`.

Main paths examined:

```text
api_dados_rio/v2/clima_pluviometro/urls.py
api_dados_rio/v2/clima_pluviometro/views.py
api_dados_rio/settings/base.py
api_dados_rio/urls.py
pipelines/rj_cor/meteorologia/precipitacao_alertario/tasks.py
pipelines/rj_cor/meteorologia/precipitacao_alertario/schedules.py
pipelines/rj_escritorio/rain_dashboard/constants.py
pipelines/rj_escritorio/rain_dashboard/schedules.py
models/clima_pluviometro/schema.yml
src/app/(demo)/sobre/sobre-content.tsx
```
