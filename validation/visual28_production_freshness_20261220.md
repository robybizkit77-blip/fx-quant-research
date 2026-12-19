# Production freshness audit — 20 December 2026 (Rome)

**Actual source:** HTTP 200 published HTML downloaded from https://robybizkit77-blip.github.io/fx-quant-research/ and verified SHA-256 `dd93dc6f9ce9e33f05bf4616019f395ef8e9cf3d6df5809dd720725864301463`. Main `82245bd720f1e8bb29630f64732108863b6f4aba`, checkpoint `50545267588`, Pages `50547552029`. Scope is inspection of embedded evidence/consumer dates and recent persistence receipts, not an all-source independent certification.

| Consumer | Actual date/state | Finding |
|---|---|---|
| FX fixing (28 pairs) | 18 Dec | Updated price history; does not certify decision frames. |
| Relative strength | 6 Dec archived fixture | Gate requires current-date `fxResearchInputs.asOf`, but payload status is BASELINE_FIXTURE_ONLY. Common nominal 2Y dates end 30 Nov; excluding CHF end 4 Dec, excluding both CHF/USD end 16 Dec. |
| USD 2Y & 10Y | 4 Dec | Assembly logs: DGS2 FRED shared view overlap; DGS10 HTTP 403. Official Treasury CSVs 2025 and 2026 match 481/481 values each; ten new observations each through 18 Dec. Graph views omit four genuine dates each (22, 23, 24, 29 Sep); exact matches on all 307 existing common values. Draft PR repairs with immutable macro prefix and atomic pair promotion. |
| CHF 2Y/10Y | 30 Nov | Persistence `155965989696`: 7,869 matching observations each, no new period from exact SNB cube; current daily SNB public page exposes 10Y through 18 Dec, but not a verified matching 2Y. No false date or proxy. |
| FX macro alternatives | EUR credit Oct, CAD credit Sep; package 6 Dec | Dedicated EUR and CAD series absent as identical canonical macro rows; must reconcile current official inputs (not update date alone). CHF credit/labour pilot must be independently reviewed. |
| Pricing 3m/6m/12m | USD GBP JPY CHF CAD 3–4 Dec; EUR 26 Nov–4 Dec; AUD/NZD 18 Dec | Six G8 pricing archives lag latest market session; source and instrument must be checked separately. Do not equate sovereign rates to OIS. |
| Central banks | JPY decision 30 Oct, next meeting 18 Dec, review 5 Dec | Japanese decision record stale; verify official BoJ release and independent update. Other seven records reviewed 17 Dec. |
| Cross asset | 16–18 Dec | Seven dated series; exact source latency must be checked independently for each. |
| COT | 16 Dec in snapshot | Observation/release date semantics and publisher completeness still to audit. |
| Liquidity/credit | Per series from Jul to Dec | Some consumer-level as-of fields still show July/Aug/Sep despite more recent linked histories. Audit each series frequency and display labels; monthly/quarterly dates alone do not prove staleness. |
| Calendar | Coverage verified 5 Dec for 7 Dec–5 Jan | Calendar needs actual event/release re-verification; start/end horizon not evidence of fresh review. |
| Editorial | 19 Dec | Current edition hash matches checkpoint. Not equivalent to calculated-model freshness. |

## Acceptance
No blanket site-complete statement. For each dependency: official source release status, input identity/period, full continuity, consumer's actual observation date, recomputation and browser result. No score weights or graphic changes. Publish only verified results. The treasury PR is a local publisher-receipt replay with 4 regression tests, not a production deployment.

Source notes: https://data.snb.ch/en/publishingSet/A (last publication 1 Dec), https://www.snb.ch/en/srv/current_interest_exchange_rates (10Y, not 2Y daily summary), https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve.
