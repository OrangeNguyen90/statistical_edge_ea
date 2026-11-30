# MASTER-DATA-001 — frozen engineering and source qualification protocol

Registered 2026-11-30 before implementation or feature execution. Inherited
commit: `965eced`. This is a data/algorithm qualification, **not a new predictive
trial**. No parameters will be fitted, no thresholds searched and no trading
returns produced. The existing negative ML/DL experiments remain authoritative.

## Authorized implementation

1. Immutable, hash-checked local CFTC CSV/TXT snapshots. Support explicitly
   selected Legacy, Disaggregated and TFF families and futures-only/combined
   scopes. Keep groups distinct, original raw bytes, report date, unknown
   publication time as null, local receipt/availability time and revision hash.
   No assumed Friday timestamp, no backdating a current vintage.
2. As-of selection of the latest available revision **per observation date**.
   Duplicate/ambiguous revisions fail; staleness is measured from observation,
   not from a newly downloaded file. No CFD tick-volume substitution for OI.
3. Descriptive COT net, delta, net/OI, rolling index, midrank percentile and
   population z-score; OI ratio/delta/z-score. Windows 13/26/52/156 observed
   reports, explicitly not guaranteed consecutive weeks. No directional rules.
4. Closed D1 observed-bar IPDA 20/40/60/80 ranges, ADR5 and synchronized relative
   strength (5/10/20/40/60/120 observed intervals). No claim of exchange-session
   calendar verification, causal institutional order flow or forecast skill.
5. ML/DL feature availability contract: finite values, source hashes, exact
   schema, no future inputs, and no silent zero imputation. Existing historical
   evaluation does not automatically receive the new features.

## Real-data qualification fixed before execution

- Import the existing `E:/Project/global_futures_oi/data/cfc/raw/FinFutYY.txt`
  as TFF futures-only, preserving it unchanged. Claimed CFTC origin is not
  authenticated by importing a local file. Do not read credentials or mutate
  the related databases/projects.
- Report input/output hashes, actual row/market/date coverage and availability.
  Test historical as-of returns no records; summarize availability/staleness
  using a fixed 14-day maximum age. Retain stale/missing exclusions.
- Read existing broker D1 data for coverage only. Do not score new price
  features on broker history in this engineering run; no commodity selection
  can be inferred from EURUSD. Test algorithms using labeled artificial unit
  fixtures only.
- Run focused leakage/schema/revision/clock/identity tests and the complete
  existing unittest suite. Fixture training remains software evidence only.

## Subsequent empirical trials (not authorized by this protocol)

Freeze separate registrations for each feature ablation, tree model, neural
architecture, blend and threshold. Require vintage-qualified market data,
verified instrument mapping, executable costs and a predeclared opportunity
policy. Compare frequency and regularized logistic, then a fixed tree baseline
on matched chronological folds. Fit scalers on train, calibration on a later
prefix, purge full planned horizons, embargo and keep simultaneous events
together. Use chronological out-of-fold predictions for stacking; never fit
ensemble weights on evaluation labels. Require consistent score improvements,
cost-stressed net expectancy with dependent-sample uncertainty and multiplicity
control before multi-branch/sequence models. No previous months are a fresh
final holdout. Prospective data collection and demo gates remain unresolved.
