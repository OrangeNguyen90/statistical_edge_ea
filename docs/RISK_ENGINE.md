# Independent research risk engine

The implementation in [risk.py](../src/ict_statistical_edge/risk.py) has no order API. `RiskDecision.execution_allowed` always returns false; a research sizing result cannot activate demo or live trading.

Defaults are 0.5% equity per trade, 1% aggregate open/pending stop risk, 2% daily loss, 4% weekly loss, 8% peak equity drawdown and a three-loss trigger. These are planned risk budgets, not guaranteed loss bounds. There is no martingale, grid or full Kelly sizing.

Use explicit `initialize_new_account` only after reconciling an account. Store checkpoints under the Git-ignored `runtime/` directory. Subsequent `observe_account`/`assess` operations require the existing checkpoint; missing, corrupt, wrong-account or changed-limit files are rejected. Account/currency/configuration binding, a checksum, atomic file replacement and an exclusive lock detect common accidental failures. The checksum is not authentication; a filesystem rollback or an omitted broker event is not automatically detected. A crash leaving a lock requires manual review.

The caller must supply reconciled account-currency equity, every closed trade exactly once, all open and pending stop-loss exposure without netting credit, free margin, volume specifications and a verified conservative per-lot cash loss/margin calculation. Stop loss, commission and adverse slippage are separate cash components and must not overlap. Broker `OrderCalcProfit`/`OrderCalcMargin` reconciliation is still required; the module never assumes a universal tick value or FX conversion. Nonlinear margin schedules need a conservative bound and a later actual-order check.

Sizing floors exact fractional volume steps and refuses a broker minimum that exceeds available risk or margin. All evidence gates default false, including valid data, calibration, model, costs, stops, execution, connection, spread, volatility, drift and validated positive EV. Model output cannot override the limits.

UTC daily and weekly anchors use a conservative observed boundary rule. Existing period breaches are checked before resetting anchors; triggered halts and loss streaks persist across restarts and period rollovers. There is deliberately no automatic clear-halt operation. Deposits, withdrawals, missing reconciliation events, account migration and halted-state recovery require a separately reviewed policy.

The module blocks new research allocations when halted. It does not force-close or modify existing positions. Future execution integration must preserve verified broker stops, stop opening new orders, reconcile existing positions, and apply a separately tested exit policy instead of indiscriminate liquidation. No such execution policy is active in this repository.
