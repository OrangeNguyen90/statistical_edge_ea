# Mathematical definitions and implementation boundaries

These are operational research definitions, not claims that ICT terminology
has a unique scientific meaning or that institutions use these algorithms.
`i` is a fully closed bar; `O,H,L,C` are bid OHLC. Candidate availability is
the maximum availability of every input and confirmation candle. Open/high/
low/close of an unclosed higher timeframe candle are hidden. Confirmed swing
timestamps differ from the earlier pivot timestamp. Every formula variant
needs registration before empirical evaluation.

## Existing detectors retained unchanged

[patterns.py](../src/ict_statistical_edge/patterns.py) is authoritative for
the ten existing definitions. ATR14 is the arithmetic mean of
`max(H-L, abs(H-C_previous), abs(L-C_previous))` over 14 completed bars.
Existing HTF bias compares MA10 and MA20 of completed observed closes; it is
not an implemented structural BOS/MSS engine.

| Detector | Implemented definition |
| --- | --- |
| Engulfing | Opposite previous/current candle directions; current body inclusively covers previous body |
| Pin rejection | Body <= 0.35 range; rejection wick >= max(2 body, 0.5 range); close beyond range midpoint |
| Inside breakout | Previous bar strictly inside its mother; current close beyond mother high/low |
| Outside reversal | Current high above and low below previous; closes opposite previous direction in outer third |
| Range breakout | Close beyond preceding 20-bar high/low |
| False breakout | Wick beyond preceding 20-bar extreme; close back inside with rejection direction |
| Liquidity sweep proxy | Raid preceding five-bar extreme, close back across it, directional body >= 0.5 ATR |
| Trend pullback | MA10 versus MA20 direction; previous opposing candle; current close resumes beyond previous high/low |
| Compression breakout | Previous five mean ranges <= 0.65 earlier fifteen mean ranges; current close breaks five-bar box |
| Fair value gap | Bullish L_i > H_(i-2) or bearish H_i < L_(i-2), matching candle direction, current body >= 0.8 ATR |

The FVG body filter belongs to this repository's version; it is not silently
changed to a middle-candle filter. No observed order book, hidden stop quantity
or institutional activity is inferred from these OHLC proxies.

## Implemented new descriptive calculations

In [cot_data.py](../src/ict_statistical_edge/cot_data.py), each series key is
`source × instrument × report family × futures/options scope × trader group`.
For the final n available observations (including latest), define:

- `N=L-S`; `delta_N=N_t-N_previous`; `N/OI` when current OI > 0.
- `COT_index=100*(N_t-min(N))/(max(N)-min(N))`.
- `z_N=(N_t-mean(N))/population_sd(N)`.
- `midrank=(count(N<N_t)+0.5*count(N=N_t))/n`.
- `OI_ratio=OI_t/mean(OI)`; `delta_OI=OI_t-OI_previous`; OI z-score analogously.

Flat denominators produce undefined (`None`), not 0 or certainty. Feature
packets reject partially undefined vectors. Windows count observed reports,
with non-seven-day gaps reported. They are not silently called 13/26/52/156
consecutive weeks. Positive OI change does not identify buying or selling;
combined reports cannot be summed with futures-only or across report families.

In [market_context.py](../src/ict_statistical_edge/market_context.py):

- IPDA proxy: for last n=20/40/60/80 closed observed D1 bars,
  `RH=max(H), RL=min(L), EQ=RL+(RH-RL)/2`,
  `position=(latest_C-RL)/(RH-RL)`. Position >0.5 is premium, <0.5 discount.
  Zero range is unavailable. Current forming day is excluded. No automatic
  reversal inference, trading-day calendar claim, quarterly roll or liquidity map.
- `ADR5=mean(H-L)` over five completed observed D1 bars. It is neither sigma
  nor an estimate of remaining intraday tradable range.
- Relative strength: synchronized closes over n intervals; `ROC=C_t/C_(t-n)-1`,
  `r_j=C_j/C_(j-1)-1`, `volatility_adjusted_ROC=ROC/(sd_population(r)*sqrt(n))`.
  Rank ROC descending, equal returns share rank. Full timestamp grids must
  match. This statistic is not Sharpe, expected profit or a commodity selection
  recommendation; return/roll/currency basis remains a source prerequisite.
- Monthly seasonality: source-certified complete UTC calendar months, selected
  month across exactly previous 5/10/15/20 calendar years; current year excluded.
  Missing year => unavailable. `r=C/O-1`; sample standard deviation; downside
  deviation `sqrt(mean(min(r,0)^2))`; positive frequency; mean/median; long-side
  maximum adverse/favorable excursion from month open using L/O and H/O.
  Split-half means and sign agreement describe stability. IID bootstrap of
  yearly returns (1,000 draws, seed 42) yields descriptive percentile bounds;
  these are not calibrated trading confidence or dependence/multiplicity-adjusted
  intervals. No outliers removed. No real multi-year seasonal study has run.
- Session anchors: IANA timezone conversion with ambiguous/nonexistent DST
  local times rejected. NY midnight is 04:00 UTC in EDT and 05:00 UTC in EST
  (11:00/12:00 Vietnam). An anchor timestamp does not create a price quote.

All price-return functions require positive price OHLC. Negative-price futures
need a separately registered cash-return/contract-size convention. Arbitrary
back-adjusted continuous futures are not accepted as economically comparable
returns merely because their prices pass the numeric checks.

## Proposed ICT definitions requiring implementation and preregistered tests

The following definitions are specifications, **not implemented detectors**.
Thresholds `k, epsilon, d, b` and tie policies must be fixed before each trial.

| Element | Quantitative proposal and confirmation time |
| --- | --- |
| Swing | High pivot exceeds k left and k right highs; low analogously; strict ties rejected; available only at close of rightmost confirming bar |
| HH/HL/LH/LL | Compare successive confirmed same-type pivots; no retroactive use at pivot time |
| BOS | Closed price exceeds prior confirmed swing in active structural direction by b ticks; publish on break close |
| MSS | After defined sweep, closed price breaks last opposing confirmed swing; state transition at break close, not retrospectively |
| Displacement | Signed body/lagged ATR >= d and body/range >= b, with speed measured in actual elapsed seconds; lagged ATR excludes displacement candle for this proposed variant |
| OB | Last opposite candle before a qualifying displacement/BOS; zone fixed to registered body or wick policy; confirmed only when break/displacement is complete |
| IFVG | Registered FVG invalidated by opposing close beyond distal bound; opposite role recognized at that close |
| Breaker | Previously confirmed OB invalidated by opposite structural break; no earlier reassignment |
| Mitigation/rejection block | Separate variants of confirmed structure plus return/rejection, with explicit bounds; do not rename any opposite candle |
| BPR | Positive-width intersection of separately confirmed opposite FVG zones; available at later confirmation |
| EQH/EQL and liquidity pool | Two or more confirmed pivots within epsilon ticks/ATR; proxy cluster, not known pending orders |
| Sweep/rejection vs acceptance | Wick beyond registered extreme followed by close back; acceptance requires registered consecutive closes beyond extreme |
| PD mitigation | Directional penetration depth clipped to [0,1]; retest counts only transitions outside→inside after confirmation; invalidation close threshold fixed |
| OTE | With causally confirmed anchors A,B, retracement `(B-P)/(B-A)` for upward impulse, symmetric downward; register bands before testing |
| SMT | Matched confirmed swing events with bounded lag, synchronized market sessions, prior-window correlation gate; invert relation for negatively correlated pair; missing counterpart => unavailable |
| ICT deviation projection | `anchor + multiplier * signed_reference_leg`; distinct from empirical return sigma and ADR; anchor and leg must be confirmed |
| Daily/weekly profile and inducement | Labels defined after a complete profile are targets, not features at earlier entry; real-time features use only then-observed range/state |

PD records should include symbol/timeframe, type/direction, bounds/midpoint,
origin/confirmation/invalidation timestamps, mitigation, retest count, age,
displacement, range position and HTF overlap. Historical success probability
is a separately calibrated model output for a fixed candidate policy; never
assign a probability just from confluence count. CBDR, Flout and True Day Open
remain undefined until a cited, testable convention and source sessions exist.

## Labels, probabilities, costs and risk

Inherited three-way labels retain WIN/LOSS/TIMEOUT and `ambiguous_stop`. Same
OHLC bar touching both barriers is assigned LOSS under a conservative policy,
not claimed observed SL-first. Full planned horizon must be available and
continuous even if an earlier exit is observed. Each 2R/3R/4R/5R target is a
different candidate with its own fixed entry/stop/horizon, not interchangeable
probabilities. MFE/MAE/path duration heads and structural-stop optimization
are not yet implemented in this phase.

`EV=sum(p_k * E[R_net|k,train])` includes TIMEOUT and costs once. When using
gross class returns, subtract explicit cost separately once. Historical class
means are an exploratory approximation, not an EV lower confidence bound.
Risk limits, persistent halts and verified cash-per-lot calculations remain
independent in [risk.py](../src/ict_statistical_edge/risk.py); new features do
not change risk budgets or execution permission.
