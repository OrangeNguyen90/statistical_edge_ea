# Data source registry — 2026-11-30

Identity hashes do not authenticate a provider. Preserve raw exports and prior
revisions; never overwrite them with an updated dashboard projection. Units,
contract scope, price basis and source symbol mapping are part of identity.

| ID / source | Observed local coverage | Availability / revision rule | Permitted use and unresolved gate |
| --- | --- | --- | --- |
| BROKER-EURUSD-001, Exness-MT5Trial6 | M5/M15/H1/H4/D1, 2025-08-01–2026-10-30; 134,431 rows | Existing source metadata and hashes; closed candle times in historical development simulations | Prior development only; missing ticks/M1, verified cash costs, session calendar, fresh holdout; not a commodity universe |
| ECB-USD-001, official ECB-format XML | 7,146 reference observations, 1999-01-04–2026-11-27 | Available from local import 2026-11-30T03:02:22.091085Z; current vintage, no historical release archive | Information/reference only; cannot enter earlier historical training or stand in for DXY/broker fills |
| CFTC-TFF-LOCAL-001, related-project FinFutYY.txt | 3,625 report rows, 107 financial market codes; 2026-01-06–2026-10-13 | New immutable snapshot, receipt 2026-11-30T08:16:16.000441Z; publication null; per-row revision hash and raw hash | Actual local raw source, upstream authenticity not independently verified. All latest observations stale at 14-day gate. TFF groups are not Legacy commercial or Disaggregated managed money |
| CFTC-RELATED-DB, global_futures_oi | Schema/source code inspected; database coverage not queried | COTObservation has first observed_at/checksum; upsert dashboard tables alone cannot prove vintages | Optional future read-only export from append-only table, with metadata/hash receipt mapping; no database modifications or credential access performed |
| CFTC-FORMAT-FIXTURES, crawl_data_finance | Source-format samples, not full archives | Fixture provenance inspected | Parser reference only; not research/training corpus |
| CFTC-COMMODITIES | No qualified multi-year local corpus in this package | Need Legacy/Disaggregated family, scope, market mapping and archived receipts/releases | Acquire legal official archive; current download available now only. No substitution of Tuesday observation for release |
| EXCHANGE-OI-DAILY | Not available | Exchange final/preliminary/revised timestamps, contract ID and expiry mandatory | COT weekly aggregate and CFD tick volume cannot substitute for daily contract OI |
| COMMODITY-OHLC-ROLL | Not available | Raw individual contracts, sessions, expiry, roll rule and adjustment-vintage ledger | Needed for 5/10/15/20-year seasonal analysis and cross-market ranking; handle negative prices with a different return convention |
| MACRO-VINTAGE / ECON-CALENDAR | Not available | Observation, scheduled release, actual publication, first receipt, revision and vintage | CPI/PCE/NFP/FOMC/EIA/WASDE actual/revised values only after publication; forecasts need independently archived pre-release timestamp |
| DXY / YIELDS / EQUITIES | Not qualified | Timezone/session alignment, licensing, source/contract mapping and publication lags | Required for intermarket/SMT tests; EURUSD or ECB rates are not DXY |

## Import contract

[CFTC importer](../src/ict_statistical_edge/cot_data.py) accepts an already
obtained CSV/TXT with explicitly selected family and scope. It recognizes
canonical CFTC headers and limited documented Legacy spelling aliases;
unrecognized vendor schemas fail instead of guessed mappings. Market codes
retain leading zeroes. Duplicate market/date rows, mixed families, conflicting
date fields, missing positions, noninteger/negative positions, group position
above total OI and future observation dates are rejected.

The importer copies raw bytes into a new directory, sets receipt from its own
clock, validates all rows, writes normalized JSONL, then publishes a manifest.
Failure may leave an auditable partial directory without manifest; it is not a
valid snapshot. The loader verifies raw/normalized hashes and re-derives every
normalized row. Publication is unknown, not a guessed Friday 15:30 release.
Current import cannot authorize history before receipt. Future adapters for
documented historical vintages must be separately reviewed; the low-level
parser's timestamp parameter is not a production backdating feature.

The immutable generic [Observation contract](../src/ict_statistical_edge/point_in_time.py)
can represent macro/OI values, but no production macro/news API adapter has
been implemented or empirically qualified in this phase. Source identity must
encode units and reporting basis in its schema. Database, Parquet and network
connectors remain optional; no dependency or empty engine was added for them.

## Provenance and freshness

Select the latest receipt known at the signal for **each observation date**,
then order by observation date. A later revision to an old observation never
replaces a newer observation. Same-date/same-receipt collisions fail closed.
Maximum age is measured from observation date UTC midnight, conservatively;
downloading an old observation again does not refresh it. All rolling inputs
must have availability <= signal. Current-vintage historical rows may be used
for descriptions now, not for reconstructing what was known years ago.

Reports retain source/code/protocol hashes. Hashes are integrity checks, not
signatures: a writer controlling both raw and manifest could forge them. No
claim of independently authenticated CFTC origin or tamper-proof storage.

Official source material reviewed in this phase: [CFTC report overview](https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm)
and [Disaggregated explanatory notes](https://www.cftc.gov/MarketReports/CommitmentsofTraders/DisaggregatedExplanatoryNotes/index.htm).
TradingView/Barchart remain reference options with licensed exports only;
neither was scraped or treated as acquired market data.
