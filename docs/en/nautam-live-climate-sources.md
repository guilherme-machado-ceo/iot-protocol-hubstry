# NAUTAM-DT-04B — Smart Climate: alternative sources

**English** | [Português](../pt/nautam-live-clima-fontes.md)

The controlled Portuguese class tokens are preserved throughout this
translation: QUASE TEMPO REAL means near-real-time, and HISTÓRICA means
historical.

## 1. Executive result

None of the four candidate sources passed all the scientific, technical, and
legal criteria for the operational vertical.

Final classification, in the mandatory order:

1. **CEMADEN:** `NOT TESTED` due to the sandbox network block. Documentary
   latency: `QUASE TEMPO REAL`.
2. **INMET:** `NOT TESTED` due to the sandbox network block. Automatic API:
   conditionally `QUASE TEMPO REAL`; BDMEP: `HISTÓRICA`.
3. **NOAA MADIS:** `HOLD`. Documentary latencies: `QUASE TEMPO REAL` and
   `HISTÓRICA`. Restrictions vary by provider, and useful coverage in Rio de
   Janeiro was not proven.
4. **NOAA ISD:** operational `FAIL` and `HISTÓRICA`. The product stopped
   receiving updates in August 2025.

Because no source received `PASS`, M03 was not started. No adapter, map,
fixtures, harmonic frame, or operational integration was created.

The negative Alerta Rio report in `docs/pt/nautam-live-clima.md` remains
unchanged.

## 2. Baseline, scope, and method

The investigation started from
`main@1f1de89389bb44bb987955a8cfdf684b0c15af50`, the merge of PR #71.

Qualification was sequential. Each candidate was investigated only after the
previous one failed to pass the gate. Forecasts, reanalyses, and interpolated
fields were not used as substitutes for physical observations.

The order CEMADEN, INMET, NOAA MADIS, and NOAA ISD is the specific order
approved for NAUTAM-DT-04B. For this investigation only, it replaces the
previous generic queue recorded in the Nautam Live backlog. PNBOIA and SPTrans
were not evaluated because they do not belong to this delivery sequence. The
historical specification was not changed silently.

For each source, the investigation sought:

- endpoint and actual HTTP response;
- documentation and contract;
- license applicable to the data;
- permission for commercial use and fixtures;
- station identifiers;
- precipitation unit and window;
- distinction between zero, absent, null, and error;
- frequency, latency, and history;
- quality flags;
- limits and authentication;
- coverage in the municipality, Metropolitan Region, and state of Rio de
  Janeiro.

Queries were minimized. No attempt was made to bypass CAPTCHA, proxy,
authentication, or a technical restriction.

## 3. Common network limitation — B1

The sandbox proxy blocked connections to the domains of all four candidates.
The recurring result was:

```text
HTTP do proxy: 403 Forbidden
Servidor: squid
Erro: CONNECT tunnel failed
Código HTTP da origem: 000
IP remoto da origem: não observado
```

This result was not treated as source unavailability. When there was no other
conclusive documentary obstacle, the operational classification remained
`NOT TESTED`.

The exact endpoints for later repetition in GitHub Codespaces are in section 9.

## 4. Candidate 1 — CEMADEN

### 4.1. Classification

- **Gate:** `NOT TESTED`.
- **Documentary latency:** `QUASE TEMPO REAL`.
- **Measured latency:** `NOT TESTED`.
- **License:** `HOLD`.
- **Fixtures:** not authorized at this stage.

The National Center for Monitoring and Early Warning of Natural Disasters
(Centro Nacional de Monitoramento e Alertas de Desastres Naturais, CEMADEN)
describes automatic rain gauges that measure rainfall in millimetres,
accumulate data every ten minutes, and send it for viewing in practically real
time.

The institutional material also states that the map supports querying and
downloading observational data. This demonstrates a public purpose, but it does
not replace an explicit license for commercial use and fixture redistribution.

### 4.2. HTTP obtained

The addresses provided in the scope and the institutional map were queried:

```text
https://sws.cemaden.gov.br/
https://www2.cemaden.gov.br/pluviometros-automatico/
https://www.cemaden.gov.br/mapainterativo/
```

All connections were blocked by the sandbox tunnel before reaching the origin.
No CEMADEN response, redirect, content, or authentication was observed.

### 4.3. CEMADEN matrix

- **Per-station endpoint:** `NOT TESTED`. No public API contract was confirmed.
- **API documentation:** `HOLD`. Institutional map documentation exists, but
  there is no versioned API schema.
- **Data license:** `HOLD`. No dataset-specific license was found.
- **Commercial use:** `HOLD`. Public, free, or downloadable does not prove
  permission for commercial redistribution.
- **Stable IDs:** `NOT TESTED`. The inventory was not accessed.
- **Unit:** millimetres, according to institutional material; the actual field
  was not observed.
- **Window:** ten minutes as declared; no confirmation of block, rolling window,
  or increment.
- **Zero, absent, null, and error:** `NOT TESTED`. Without a schema or actual
  payload, it was not possible to distinguish 0 mm, null, absent field, HTTP
  failure, timeout, or invalid response.
- **Frequency:** ten minutes as declared; publication and delay were not
  measured.
- **Latency:** documentary “practically real time”; no numerical SLA.
- **History:** query and download are described, but period and granularity were
  not confirmed.
- **Quality flags:** `NOT TESTED`.
- **Limits:** `HOLD`; no official quota was found.
- **Authentication:** `NOT TESTED`.
- **Rio/RMRJ/RJ:** `NOT TESTED`. There are expansion initiatives in the state,
  but no validated operational inventory.

### 4.4. CEMADEN decision

CEMADEN cannot receive `PASS` or `FAIL` in this environment. Testing in
Codespaces must obtain the inventory, an actual response, and the terms
applicable to the data before any fixture is created.

## 5. Candidate 2 — INMET

### 5.1. Classification

- **Gate:** `NOT TESTED`.
- **Automatic stations:** conditionally `QUASE TEMPO REAL`, with a documented
  hourly cadence.
- **BDMEP:** `HISTÓRICA`.
- **License:** `HOLD`.
- **Fixtures:** not authorized at this stage.

The National Institute of Meteorology (Instituto Nacional de Meteorologia,
INMET) states that meteorological data is public, free, and available through
the portal. The same documentation states that automatic stations collect data
every hour.

These statements do not identify a specific license that unequivocally permits
commercial use, modification, and redistribution of the observations.

### 5.2. HTTP obtained

The following were queried:

```text
https://portal.inmet.gov.br/paginas/catalogoaut
https://bdmep.inmet.gov.br/
https://apitempo.inmet.gov.br/estacoes/T
```

The connections were blocked by the sandbox tunnel. No API payload, station
inventory, or BDMEP screen was received from the origin.

### 5.3. INMET matrix

- **Operational endpoint:** `NOT TESTED`. The `apitempo.inmet.gov.br` base is
  known, but it did not respond in this environment.
- **Documentation:** `HOLD`. An official manual exists but was inaccessible in
  this session.
- **Data license:** `HOLD`. “Public and free” does not define a redistribution
  license.
- **Commercial use and fixtures:** `HOLD`.
- **Stable IDs:** `NOT TESTED`. The expected field is `CD_ESTACAO`, but the
  inventory was not validated.
- **Unit:** millimetres are used by the portal; the concrete field was not
  observed.
- **Window:** `HOLD`. The hourly cadence does not prove the semantics of the
  accumulation.
- **Zero, absent, null, and error:** `NOT TESTED`. Without an actual payload and
  accessible manual, it was not possible to distinguish 0 mm, null, absent
  field, textual marker, HTTP failure, timeout, or invalid response.
- **Frequency:** hourly for automatic stations, according to the documentation.
- **Latency:** `HOLD`. There is no SLA or direct measurement.
- **History:** BDMEP is documented for daily series; it is a historical product,
  classified as `HISTÓRICO`, with updates that may take up to 90 days.
- **Quality flags:** `NOT TESTED`.
- **Limits:** `HOLD`; no quota or `429` rule was confirmed.
- **Authentication:** `NOT TESTED`.
- **Rio/RMRJ/RJ:** `NOT TESTED`; no code was assumed from memory.

### 5.4. INMET decision

The automatic API can pass only after a `2xx` response, current contract, data
license, Rio de Janeiro inventory, and unambiguous precipitation semantics are
obtained. BDMEP alone cannot receive an operational `PASS` because it is
historical.

## 6. Candidate 3 — NOAA MADIS

### 6.1. Classification

- **Gate:** `HOLD`.
- **Operational endpoint:** `NOT TESTED` due to the network block.
- **Latencies:** `QUASE TEMPO REAL` and `HISTÓRICA`.
- **License:** depends on the network and provider.
- **Fixtures:** blocked until a fully distributable subset is selected.

The Meteorological Assimilation Data Ingest System (MADIS) of the National
Oceanic and Atmospheric Administration (NOAA) aggregates government, private,
and volunteer data. It cannot be treated as a single unrestricted dataset.

### 6.2. HTTP obtained

The portal, data domain, and declared public directories were queried:

```text
https://madis.ncep.noaa.gov/
https://madis-data.ncep.noaa.gov/
https://madis-data.ncep.noaa.gov/madisPublic1/data/
```

The tunnel blocked the connections before NOAA. It was not possible to list or
download a NetCDF file.

### 6.3. MADIS matrix

- **Documentation:** documentary `PASS` for the database, formats, variables,
  quality control, and restrictions.
- **Endpoint:** documentary `PASS` and operational `NOT TESTED`.
- **Authentication:** `HOLD`. NOAA has an account request process and also
  directories presented as public; actual behaviour was not confirmed.
- **Limits:** `HOLD`; no public quota was confirmed.
- **Frequency:** continuous METAR; five-minute processing cycles. Mesonets vary
  between providers.
- **Latency:** documented average close to eight minutes after receipt, with no
  per-station SLA.
- **History:** documented preservation since 1 July 2001.
- **IDs:** documented structure; stability in Rio was not confirmed.
- **Coverage:** global for METAR, with the PCDINPE network mentioned in Brazil.
  Useful coverage in Rio/RMRJ/RJ was not proven.
- **Unit:** precipitation is documented in metres; integration would require an
  explicit conversion to millimetres.
- **Window:** `HOLD`. There are variables for 5 minutes, 1, 3, 6, and 24 hours,
  as well as total; the semantics vary by provider.
- **Zero, absent, null, and error:** `HOLD` until `_FillValue`, `missing_value`,
  legitimate zero, and QC flags are inspected in an actual file. Transport
  failure, absent file, or invalid NetCDF must remain an error, never zero.
- **QC flags:** documentary `PASS`. There are indicators for rejection,
  questioning, intervention, interpolation, and correction.
- **General license:** `HOLD`. The distribution category is defined by the
  provider.
- **Commercial use and fixtures:** `HOLD`. The absence of restrictions on the
  METAR subset does not release all MADIS networks or prove that rainfall
  observations in Rio may be redistributed as fixtures.
- **Redistribution:** only fully distributable networks may be candidates. Other
  categories prohibit redistribution or publication.
- **MADIS METAR:** documented as unrestricted, but suitable precipitation and
  stations in Rio were not verified.

### 6.4. MADIS decision

MADIS remains `HOLD`. A later investigation could limit the scope to MADIS
METAR, but this does not prove that there are enough stations, a common window,
and eligible precipitation in Rio de Janeiro.

## 7. Candidate 4 — NOAA ISD

### 7.1. Classification

- **Gate:** operational `FAIL`.
- **Latency:** `HISTÓRICA`.
- **Endpoint:** `NOT TESTED` due to the network block.
- **Conclusive reason:** product without updates since August 2025.

The Integrated Surface Database (ISD), also published as Global Hourly, was
replaced by the Global Historical Climatology Network hourly (GHCNh). The
National Centers for Environmental Information (NCEI) states that ISD reached
end of life on 29/08/2025 and receives no new updates.

GHCNh is outside this sprint's list and was not adopted silently.

### 7.2. HTTP obtained

The following were queried:

```text
https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database
https://www.ncei.noaa.gov/data/global-hourly/access/2026/
https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv
```

The query to the 2026 directory was a negative check for updates after end of
life, not an indication of a valid historical file. All connections were
blocked by the tunnel, with no response from the origin.

### 7.3. ISD matrix

- **Current operation:** `FAIL`; no new updates.
- **Temporal nature:** `HISTÓRICA`.
- **Operational frequency:** not applicable after the product ended. Before its
  discontinuation, observations were hourly or synoptic, and the file was
  updated daily.
- **Operational latency:** not applicable; there is no current flow for Nautam
  Live.
- **Documentation:** `PASS`.
- **History:** documentary `PASS`, with variable coverage since the beginning of
  the twentieth century.
- **IDs:** `USAF + WBAN` combination; the inventory was not received in this
  session.
- **Rio:** NCEI documents confirm the SBGL and SBRJ weather stations, but ISD
  IDs, continuity, and precipitation were not validated.
- **Unit:** groups `AA1` through `AA4` encode depth in tenths of a millimetre.
- **Window:** varies by observation. `AA1` means first occurrence, not a fixed
  window.
- **Zero and absence:** the format separates zero, dash, sentinel `9999`, absent
  group, and transport error; an actual fixture was unavailable to validate the
  parser.
- **QC flags:** documented, with codes per occurrence.
- **License:** the general NCEI policy is open for federal data, but ISD combines
  international sources with possible additional conditions.
- **Commercial use and fixtures:** `HOLD` for the specific Brazilian series.
- **Authentication and limits:** `NOT TESTED` and `HOLD`, respectively.

### 7.4. ISD decision — B2

Even if the endpoint, license, and stations were confirmed, a discontinued and
historical-only source cannot receive `PASS` for Nautam Live. The operational
result remains `FAIL`.

## 8. Final comparison matrix

### 8.1. CEMADEN

- Gate: `NOT TESTED`.
- Class: documentary `QUASE TEMPO REAL`.
- Main blocker: network, API contract, and data license.
- Implementation: not authorized.

### 8.2. INMET

- Gate: `NOT TESTED`.
- Class: automatic conditionally `QUASE TEMPO REAL`; BDMEP `HISTÓRICA`.
- Main blocker: network, accumulation semantics, and data license.
- Implementation: not authorized.

### 8.3. NOAA MADIS

- Gate: `HOLD`.
- Class: `QUASE TEMPO REAL` and `HISTÓRICA`.
- Main blocker: per-provider restrictions and unverified coverage in Rio.
- Implementation: not authorized.

### 8.4. NOAA ISD

- Gate: operational `FAIL`.
- Class: `HISTÓRICA`.
- Main blocker: end of life in August 2025.
- Implementation: prohibited by B2.

### 8.5. Conclusion

No source passed. The investigation ends here without indefinitely expanding
the scope to GHCNh, other NOAA networks, or state sources.

## 9. Endpoints for GitHub Codespaces — B1

Later tests must record status, redirects, content type, size, and query time.
They must not bypass authentication or CAPTCHA.

### 9.1. CEMADEN

```text
https://sws.cemaden.gov.br/
https://www2.cemaden.gov.br/pluviometros-automatico/
https://www.cemaden.gov.br/mapainterativo/
https://mapainterativo.cemaden.gov.br/
https://www.gov.br/cemaden/pt-br/rede-observacional/perguntas-frequentes
```

Verify inventory, payload, IDs, unit, window, flags, authentication, limits, and
dataset license.

### 9.2. INMET

```text
PORTAL=https://portal.inmet.gov.br
API=https://apitempo.inmet.gov.br
GET $PORTAL/paginas/catalogoaut
GET $PORTAL/manual/manual-de-uso-da-api-esta%C3%A7%C3%B5es
GET $API/estacoes/T
GET $API/estacao/{DATA_INICIAL}/{DATA_FINAL}/{CD_ESTACAO}
GET https://bdmep.inmet.gov.br/
```

The station code must come from the actual inventory. Do not assume identifiers
from memory.

### 9.3. NOAA MADIS

```text
DOC=https://madis.ncep.noaa.gov
DATA=https://madis-data.ncep.noaa.gov/madisPublic1/data
GET $DOC/madis_restrictions.shtml
GET $DOC/mesonet_providers.shtml
GET $DOC/madis_metar.shtml
GET $DOC/madis_sfc_qc.shtml
GET $DATA/point/metar/netcdf/
GET $DATA/LDAD/mesonet/netCDF/
```

Start with the index and a small file. Confirm provider, distribution category,
`stationId`, coordinates, precipitation, unit, window, and QC.

### 9.4. NOAA ISD

```text
NCEI=https://www.ncei.noaa.gov
GET $NCEI/pub/data/noaa/isd-history.csv
GET $NCEI/pub/data/noaa/isd-format-document.pdf
GET $NCEI/data/global-hourly/access/2025/{USAF_WBAN}.csv
GET $NCEI/operating-system-upgrade-outage
```

These tests are only for history and fixtures, not to reopen the ISD operational
gate.

## 10. M03 — conditional implementation

**Status: not started.**

Without a `PASS` source, the following were not created:

- adapter;
- climate configuration;
- climate types;
- station map;
- fixtures;
- normalization;
- HPM-D48 frame;
- reconstruction tests;
- integration with ingestion, API, dashboard, or database.

H16, Omnigrid, and HPM-D48 remain unchanged.

## 11. A1–A4

- **A1:** no HTML was scraped, and no substitute API was adopted.
- **A2:** no new numerical comparison was made. Without a `PASS` source, actual
  range, and actual fixtures, repeating the comparison would create results
  without a physical basis.
- **A3:** no fixture was collected; the meteorological regime remains
  undetermined.
- **A4:** no window was adopted, and distinct windows were not mixed.

The analytical comparison of linear, root, and logarithmic normalization
remains recorded in the previous report.

## 12. Costs and operational impact

- Incremental AWS cost: **US$ 0**.
- New infrastructure: none.
- Deployment: none.
- Database or migration: none.
- Cron: none.
- Operational activation: none.
- GPU: none.

## 13. Traceability

- **M01:** completed for four candidates, in the defined order.
- **M02:** no source qualified; comparison matrix completed.
- **M03:** not started due to the absence of `PASS`.
- **M04:** this complementary document was created.
- **B1:** sandbox blocks classified as `NOT TESTED`; endpoints for Codespaces
  recorded.
- **B2:** ISD classified as `HISTÓRICA` and operational `FAIL`.
- **Alerta Rio report:** preserved without changes.
- **SMTR:** workflow, qualifier, tests, and documentation not changed.
- **Production:** no change.

## 14. Language and documentation workflow

M04 specifically required the document
`docs/pt/nautam-live-clima-fontes.md`. Therefore, that delivery did not create
an English version outside its approved scope. This translation now provides
the English counterpart and resolves parity for this document.

At that time, the `Documentation Validation` workflow was manually disabled on
GitHub. It remains manually disabled during this consolidation. Its parity job
would already have found 3 files in `docs/en` and 5 in `docs/pt` before that PR;
the new Portuguese document brought the Portuguese count to 6. Reactivating
that job required a separate decision: translate the accumulated documentation
backlog or revise the parity policy. That PR did not relax the workflow or
change its configuration. The present translation adds the previously absent
English version and restores file-count parity without reactivating or changing
the workflow.

## 15. Official sources consulted

### CEMADEN

```text
https://sws.cemaden.gov.br/
https://www2.cemaden.gov.br/pluviometros-automatico/
https://educacao.cemaden.gov.br/mapas-interativos-do-cemaden-ciencia-aplicada-na-prevencao-de-desastres/
```

### INMET

```text
https://portal.inmet.gov.br/paginas/catalogoaut
https://portal.inmet.gov.br/servicos/esta%C3%A7%C3%B5es-autom%C3%A1ticas
https://portal.inmet.gov.br/servicos/bdmep-dados-hist%C3%B3ricos
https://portal.inmet.gov.br/sobre-meteorologia
```

### NOAA MADIS

```text
https://madis.ncep.noaa.gov/madis_database.shtml
https://madis.ncep.noaa.gov/madis_restrictions.shtml
https://madis.ncep.noaa.gov/madis_metar.shtml
https://madis.ncep.noaa.gov/madis_qc.shtml
https://madis.ncep.noaa.gov/data_application.shtml
```

### NOAA ISD

```text
https://www.ncei.noaa.gov/operating-system-upgrade-outage
https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database
https://www.ncei.noaa.gov/data-submission/data-licensing
https://www.ncei.noaa.gov/pub/data/noaa/isd-format-document.pdf
```

Source content was summarized and rephrased to comply with licensing
restrictions.
