# NAUTAM-DT-04C — Smart Climate: retest in GitHub Codespaces

## 1. Executive result

No source passed qualification. M03 was not started.

- **B1 resolved:** the network block seen in Kiro's sandbox does not occur in
  GitHub Codespaces. The CEMADEN and INMET origins responded.
- **CEMADEN:** technical `HOLD` and legal `HOLD`. The API exists and has a
  published contract, but every route requires a token issued against user
  credentials.
- **INMET:** technical `HOLD` and legal `HOLD`. The station inventory is
  open, but observations were not delivered without a token.
- **No data licence located** for either source. No express prohibition was
  located either.

This document complements, without changing,
`docs/pt/nautam-live-clima.md` and `docs/pt/nautam-live-clima-fontes.md`.

## 2. Baseline, scope and method

- **Baseline:** `main@1fd8bd2`, merge of PR #72.
- **Environment:** GitHub Codespaces. No local, AWS or GCP execution.
- **Query date:** 13 Dec 2026, between 17:24:27 and 17:27:11 UTC
  (Coordinated Universal Time).
- **Order:** CEMADEN, then INMET.
- **Starting endpoints:** section 9 of `docs/pt/nautam-live-clima-fontes.md`.
- **Minimisation:** each request asked for bytes 0 to 65535
  (`Range: bytes=0-65535`), with a 25 s timeout and up to 5 redirects.
- **No circumvention:** no attempt to bypass CAPTCHA, anti-bot protection,
  authentication or tokens. No credential was requested, created or used.

### 2.1. HTTP 200 and HTTP 206

The recorded code is the final code returned by the origin, without
interpretation:

- **HTTP 206 (Partial Content):** the origin honoured the range request and
  returned only part of the resource. It is a success response. The recorded
  size is the size of the part received, not of the resource.
- **HTTP 200 (OK):** the origin ignored the range request and returned the
  whole resource, or a resource without range support.

This is why the INMET inventory shows 200 and 264,503 bytes: the server did
not honour the requested range.

## 3. HTTP evidence matrix

Each entry: UTC instant, final HTTP code, total latency, content type,
redirects and bytes received.

### 3.1. CEMADEN

National Centre for Monitoring and Early Warning of Natural Disasters
(Centro Nacional de Monitoramento e Alertas de Desastres Naturais, CEMADEN).

```text
17:24:27  206  1.05 s  text/html                  2 redir.   5,349 B
  https://sws.cemaden.gov.br/
  -> /PED/api/ui -> https://sws.cemaden.gov.br/PED/api/ui/
17:24:28  200  2.08 s  text/html; charset=UTF-8   1 redir.  70,740 B
  https://www2.cemaden.gov.br/pluviometros-automatico/
  -> http://www2.cemaden.gov.br/pluviometros-automatico/
17:24:30  404  1.09 s  application/json           1 redir.      26 B
  https://www.cemaden.gov.br/mapainterativo/
  -> https://www.gov.br/cemaden/mapainterativo/
17:24:31  206  0.70 s  text/html                  0 redir.  35,309 B
  https://mapainterativo.cemaden.gov.br/
17:24:32  206  1.48 s  text/html;charset=utf-8    0 redir.  65,536 B
  https://www.gov.br/cemaden/pt-br/rede-observacional/perguntas-frequentes
17:24:37  404  0.42 s  text/html;charset=UTF-8    0 redir.      68 B
  https://sws.cemaden.gov.br/PED/api/openapi.json
17:24:38  404  0.43 s  text/html;charset=UTF-8    0 redir.      68 B
  https://sws.cemaden.gov.br/PED/api/swagger.json
17:24:40  206  0.45 s  text/javascript            0 redir.     539 B
  https://sws.cemaden.gov.br/PED/api/ui/swagger-initializer.js
17:24:47  404  0.45 s  application/json           0 redir.       0 B
  https://sws.cemaden.gov.br/PED/rest/swagger.json
17:24:50  206  0.69 s  application/json           0 redir.  38,057 B
  https://sws.cemaden.gov.br/PED/api/ui/swagger.json
17:25:08  400  0.43 s  application/json           0 redir.      53 B
  https://sws.cemaden.gov.br/PED/rest/pcds-cadastro/cidades?uf=RJ
  (no token)
17:25:24  405  0.56 s  (empty)                    0 redir.       0 B
  GET https://sgaa.cemaden.gov.br/SGAA/rest/controle-token/tokens
17:25:24  404  0.42 s  (empty)                    0 redir.       0 B
  https://sws.cemaden.gov.br/PED/rest/controle-token/tokens
17:25:25  206  0.73 s  text/html                  2 redir.   4,027 B
  https://sgaa.cemaden.gov.br/
  -> /SGAA/api/ui -> https://sgaa.cemaden.gov.br/SGAA/api/ui/
17:25:28  206  0.43 s  application/json           0 redir.   3,584 B
  https://sgaa.cemaden.gov.br/SGAA/api/ui/swagger.json
17:25:46  206  1.15 s  text/html                  2 redir.  36,189 B
  https://www.gov.br/cemaden/pt-br/acesso-a-informacao/dados-abertos
  -> http://www.cemaden.gov.br/mapainterativo/
  -> http://www2.cemaden.gov.br/mapainterativo/
17:25:47  206  1.65 s  text/html;charset=utf-8    0 redir.  65,536 B
  https://www.gov.br/cemaden/pt-br/rede-observacional
```

Literal body of the 400 response without a token:

```json
{"Alerta": "O parâmetro token não pode ser vazio!"}
```

(Translation: "The token parameter cannot be empty!")

The 405 response shows that the token route exists but does not accept
`GET`. The SGAA specification declares `POST` with credentials in the body.
That `POST` was not executed.

### 3.2. INMET

National Institute of Meteorology (Instituto Nacional de Meteorologia,
INMET).

```text
17:26:02  200  1.85 s  text/html; charset=UTF-8   0 redir.  59,868 B
  https://portal.inmet.gov.br/paginas/catalogoaut
17:26:04  404  1.83 s  text/html; charset=UTF-8   0 redir.  59,385 B
  https://portal.inmet.gov.br/manual/manual-de-uso-da-api-esta%C3%A7%C3%B5es
17:26:06  200  1.35 s  application/json; charset=utf-8  0 redir. 264,503 B
  https://apitempo.inmet.gov.br/estacoes/T
17:26:07  206  0.59 s  text/html                  0 redir.   2,300 B
  https://bdmep.inmet.gov.br/
17:26:16  204  0.57 s  (empty)                    0 redir.       0 B
  https://apitempo.inmet.gov.br/estacao/2026-12-12/2026-12-13/A652
17:26:21  204  0.57 s  (empty)                    0 redir.       0 B
  https://apitempo.inmet.gov.br/estacao/2026-12-12/2026-12-13/A621
17:26:21  204  0.56 s  (empty)                    0 redir.       0 B
  https://apitempo.inmet.gov.br/estacao/2026-11-01/2026-11-01/A652
17:26:22  204  0.57 s  (empty)                    0 redir.       0 B
  https://apitempo.inmet.gov.br/estacao/2024-01-10/2024-01-10/A601
17:26:23  404  0.58 s  text/plain; charset=utf-8  0 redir.      79 B
  https://apitempo.inmet.gov.br/estacao/dados/2026-12-12
17:26:23  204  0.59 s  (empty)                    0 redir.       0 B
  https://apitempo.inmet.gov.br/estacao/dados/2026-12-12/1200
17:26:32  200  1.62 s  text/html; charset=UTF-8   0 redir.  59,402 B
  https://portal.inmet.gov.br/manual
17:26:58  206  0.58 s  text/plain; charset=utf-8  0 redir.      16 B
  https://apitempo.inmet.gov.br/token/estacao/2026-12-12/2026-12-12/A652/
  INVALIDO
17:27:05  000  0.56 s  (connection reset by origin)
  HEAD https://portal.inmet.gov.br/uploads/dadoshistoricos/2025.zip
17:27:06  000  0.56 s  (connection reset by origin)
  HEAD https://portal.inmet.gov.br/uploads/dadoshistoricos/2026.zip
17:27:11  000  0.56 s  (connection reset by origin)
  1-byte GET on .../dadoshistoricos/2026.zip
```

Literal body of the route with an invalid token:

```text
CHAVE INVÁLIDA!
```

(Translation: "INVALID KEY!")

Notes:

- The portal and BDMEP (Banco de Dados Meteorológicos, meteorological
  database) pages are JavaScript applications. The HTML received does not
  carry the documentation content.
- BDMEP loads an anti-bot protection script (`/TSbd/...`). No bypass was
  attempted.
- After three resets on the historical files, no further attempt was made.

## 4. Technical findings

### 4.1. CEMADEN — Data Delivery Platform (PED)

- **Contract:** Swagger 2.0, "Plataforma de Entrega de Dados (PED)" (Data
  Delivery Platform), version 2.0.2, `basePath` `/PED/rest/`, with 15 `GET`
  routes.
- **Authentication:** every route declares the mandatory `token` header
  parameter, described as a JWT (JSON Web Token) obtained from
  `/controle-token/tokens`.
- **Token issuance:** the Authentication and Authorisation Management System
  (Sistema de Gestão de Autenticação e Autorização, SGAA), version 0.0.6,
  declares `POST /controle-token/tokens`, with an "object containing the
  user's credentials" in the body.
- **Routes relevant to precipitation** (all require a token):
  - `/pcds/pcds-dados-recentes`: data for the last 3 hours;
  - `/pcds-acum/acumulados-recentes`: accumulations from the station's
    latest data;
  - `/pcds-acum/acumulados-historicos`: accumulations at a reference date;
    the specification's example `acc1hr=5.0` means 5 mm in the last hour;
  - `/pcds-cadastro/estacoes` and `/pcds-cadastro/dados-cadastrais`:
    inventory.
- **Approved network:** `rede=11` (CEMADEN), per the specification.
- **Interactive map:** the monthly download per state requires a "security
  confirmation" (CAPTCHA). It was not used.
- **Raw data:** the institutional page states that map data "have not gone
  through any processing" and may contain inconsistencies.
- **Time zone:** all CEMADEN data are declared in UTC.

### 4.2. CEMADEN — cadence varies with precipitation regime

The institutional page for automatic rain gauges declares two transmission
regimes:

- **Raining:** the station transmits accumulations, in millimetres, every
  10 minutes.
- **Not raining:** the station connects only once per hour and sends the
  0 mm accumulation for the last 60 minutes.

This cadence is documentary. No payload was received to confirm it.

Implications for a future freshness and availability model:

- **A 10-minute gap is not a failure.** In the dry regime, the absence of
  10-minute records is the expected behaviour.
- **Absence is not zero.** Before the hourly report arrives, missing data
  does not justify inferring 0 mm. Zero only exists when the station
  transmits it.
- **The delay threshold depends on the regime.** A fixed 10-minute slot
  would flag every dry station as late. A fixed 60-minute threshold would
  hide failures during rain. The model needs a threshold tied to the last
  observed regime, plus a tolerance.
- **Probable failure:** more than 60 minutes without any transmission, plus
  the tolerance, is the first sign of an inoperative station in either
  regime.
- **Windows are not mixed.** 10-minute increments and 60-minute
  accumulations are different windows. Aggregation must declare the window,
  per rule A4 of the earlier reports.
- **Regime transitions are ambiguous.** The start of rain may arrive before
  the dry hourly report that precedes it. Ordering must use the observation
  instant, not the arrival instant.

None of this was implemented. It is a requirement for when a source is
approved.

### 4.3. INMET — open inventory

- **Route:** `GET https://apitempo.inmet.gov.br/estacoes/T`, no token,
  HTTP 200.
- **Fields:** `CD_DISTRITO`, `CD_ESTACAO`, `CD_OSCAR`, `CD_SITUACAO`,
  `CD_WSI`, `DC_NOME`, `DT_FIM_OPERACAO`, `DT_INICIO_OPERACAO`,
  `FL_CAPITAL`, `SG_ENTIDADE`, `SG_ESTADO`, `TP_ESTACAO`, `VL_ALTITUDE`,
  `VL_LATITUDE`, `VL_LONGITUDE`.
- **Total:** 678 automatic stations: 557 `Operante` (operating) and 121
  `Pane` (faulty).
- **Rio de Janeiro state:** 25 stations, all `Operante`.
- **Stable IDs:** `CD_ESTACAO` (example: `A652`) and the WIGOS identifier
  (WMO Integrated Global Observing System) in `CD_OSCAR`.

Stations in the municipality of Rio de Janeiro:

- `A602` Rio de Janeiro — Marambaia;
- `A621` Rio de Janeiro — Vila Militar;
- `A636` Rio de Janeiro — Jacarepaguá;
- `A652` Rio de Janeiro — Forte de Copacabana.

Other Metropolitan Region stations present in the inventory:

- `A601` Seropédica — Ecologia Agrícola;
- `A603` Duque de Caxias — Xerém;
- `A627` Niterói.

This document records inventory metadata only. No observation payload was
received.

### 4.4. INMET — token requirement as operational evidence

INMET's token requirement is classified as **operational evidence**, not as
official documentary confirmation.

What was observed directly:

- the tokenless route `/estacao/{start}/{end}/{station}` returned HTTP 204,
  with no body, for four station and date combinations, including 2024;
- the route `/token/estacao/.../{token}` returned the text `CHAVE INVÁLIDA!`
  for a deliberately invalid token.

What was **not** confirmed:

- no official INMET document describing the token was located; the manual
  address recorded in DT-04B returned 404;
- the token route pattern and the e-mail request channel come from a
  third-party source (the INMET.jl package README), not from INMET;
- there is no proof that 204 means "token required". The behaviour is
  consistent with that reading, but the origin does not state it.

## 5. Legal gates

### 5.1. Categories used

Three distinct categories, which are not equivalent:

- **Licence not located:** no licence specific to the dataset was found on
  the pages consulted.
- **Authorisation not confirmed:** no document expressly authorises
  commercial use or redistribution of fixtures.
- **Express prohibition:** a document that forbids the intended use.

Only an express prohibition would justify a legal `FAIL`. The first two
categories lead to `HOLD`.

### 5.2. Classification

- **CEMADEN, data licence:** not located.
- **CEMADEN, commercial use:** authorisation not confirmed.
- **CEMADEN, fixture redistribution:** authorisation not confirmed.
- **CEMADEN, express prohibition:** not located.
- **INMET, data licence:** not located. There is only the statement that the
  data are "public and free of charge", recorded in DT-04B.
- **INMET, commercial use:** authorisation not confirmed.
- **INMET, fixture redistribution:** authorisation not confirmed.
- **INMET, express prohibition:** not located.

A search indicated that CEMADEN's website content would be under the
Creative Commons Attribution-NoDerivatives 3.0 licence. That indication was
not verified in the retest. Even if confirmed, it would cover the website
content, not the dataset.

Result: both sources are in legal `HOLD`, not `FAIL`.

## 6. Criteria matrix

### 6.1. CEMADEN criteria

- **Origin reachable:** `PASS`.
- **API contract:** `PASS`. PED Swagger specification published.
- **Access to observations:** `HOLD`. Requires a token with user
  credentials.
- **Inventory and stable IDs:** `NOT TESTED`. The inventory requires a
  token.
- **Observed precipitation:** documentary; payload not observed.
- **Unit:** millimetres, documentary.
- **Accumulation window:** 10 minutes when raining and 60 minutes when not,
  documentary. PED exposes accumulations such as `acc1hr`.
- **Zero and absence:** partial and documentary. See section 4.2.
- **Timeliness:** recent-data route covers 3 hours; latency not measured.
- **Quality flags:** `NOT TESTED`. Map data declared raw.
- **Licence:** not located. Legal `HOLD`.
- **Commercial use and fixtures:** authorisation not confirmed. Legal
  `HOLD`.
- **Attribution:** undefined.

### 6.2. INMET criteria

- **Origin reachable:** `PASS`.
- **API contract:** `HOLD`. Official manual not located (404).
- **Access to observations:** `HOLD`. Token required, by operational
  evidence.
- **Inventory and stable IDs:** `PASS`. `CD_ESTACAO` and WIGOS; 25 stations
  in Rio de Janeiro state.
- **Observed precipitation:** `NOT TESTED`.
- **Unit:** `NOT TESTED`.
- **Accumulation window:** `NOT TESTED`.
- **Zero and absence:** `NOT TESTED`.
- **Timeliness:** `NOT TESTED`. Annual historical files unreachable
  (connection reset).
- **Quality flags:** `NOT TESTED`.
- **Licence:** not located. Legal `HOLD`.
- **Commercial use and fixtures:** authorisation not confirmed. Legal
  `HOLD`.
- **Attribution:** undefined.

## 7. Impediments

1. **Credentials, for both sources.** CEMADEN requires a user account in
   SGAA. INMET requires a token, by operational evidence; the channel cited
   by a third-party source is `cadastro.act@inmet.gov.br`. Agents do not
   request or handle credentials. The decision belongs to the founder.
2. **Usage authorisation, for both sources.** Even with technical access,
   written authorisation for commercial use and fixture redistribution is
   missing. The path is to ask the source itself. If there is no answer, a
   request under the Access to Information Law (Lei de Acesso à Informação,
   LAI), via Fala.BR, is free of charge.
3. **Outdated endpoints in DT-04B.** The INMET manual listed in section 9.2
   returns 404, and the public `/estacao/...` route delivers no data. DT-04B
   was not edited; the correction is recorded here.

## 8. Decision

- **CEMADEN:** technical `HOLD` and legal `HOLD`. Do not adopt.
- **INMET:** technical `HOLD` and legal `HOLD`. Do not adopt.
- **M03:** not started. No adapter, map, fixture, type, normalisation,
  HPM-D48 frame or integration was created.
- **Reopening:** only after a token obtained by the founder and written usage
  authorisation, or a located licence covering the intended use.

## 9. Costs and operational impact

- Incremental AWS cost: **US$ 0**.
- No change to AWS, GCP, deploy, database, migration, SMTR cron, T0 or the
  H16 core.
- No GPU.
- The earlier Smart Climate reports were not edited.

## 10. Sources

Origins consulted in the retest: the addresses listed in section 3.

Third-party source used only for INMET's token route pattern and request
channel:

```text
https://github.com/JuliaClimate/INMET.jl
```
