# Selected research foundations

Reviewed 2026-11-26. These references justify methods and checks, not an intraday FX edge. The concrete research question and frozen settings are in [M5-COND-001](../../docs/M5_CONDITIONAL_PROTOCOL.md).

## Three conditional outcomes

For market state x and a fixed candidate c=(direction, entry policy, stop, target, horizon), estimate p_k=P(Y=k|x,c), k in {WIN,LOSS,TIMEOUT}. A softmax p_k=exp(z_k-max(z))/sum_j exp(z_j-max(z)) enforces nonnegative probabilities summing to one. Train with negative mean log p_y. The implemented MLP uses NumPy gradients, two small ReLU hidden layers and L2; it does not use PyTorch or claim a temporal architecture.

The labeling hypothesis is about the explicitly specified OHLC execution policy. Full planned horizons must be continuous and available regardless of early barrier hits. OHLC cannot establish which barrier was touched first when both occur within a bar: preserve `ambiguous_stop`, assign LOSS under the conservative policy, and require finer data before interpreting predictions as observed first-touch risk. Timeouts remain their own class even when net return is positive. Required data are broker bid bars, spreads and explicit cost assumptions; future work needs bid/ask ticks and verified cash costs.

Test via exact cutoff fixtures, full-horizon gap fixtures, as-of HTF close checks and future-suffix invariance. The first live-data development result is in [the run report](../../reports/M5_CONDITIONAL_20261126.md). This is an implementation and hypothesis screen, not proof of a trading edge.

## Calibration and scoring

- Guo, Pleiss, Sun and Weinberger, [On Calibration of Modern Neural Networks](https://proceedings.mlr.press/v70/guo17a.html), ICML 2017, pp. 1321–1330. The primary paper landing page and abstract were retrieved on 2026-11-26. The paper studies image/document classifiers and finds temperature scaling often useful; it does not establish calibration for dependent financial events.
- Use p=softmax(z/T), T>0. This trial selects one T from a small frozen grid on a separate chronological calibration interval. It is a constrained implementation, not the paper's full continuous optimization procedure.
- Compare multiclass Brier=(1/n)sum_i sum_k(p_ik-1[y_i=k])² and log loss on later development windows against training frequencies. Reliability bins retain counts; ECE is descriptive and can look small when a dominant class is predicted well. Calibration fitting is not evidence of profitable or reliably calibrated trade selection.
- Hypothesis: adding HTF context improves probability scores over a matched M5-only model. Reject progression for this fixed trial if scores fail to improve the simple reference. Record negative results rather than selecting another threshold from evaluation outcomes.

## Net expectancy and dependence

Use E[R_net|x,c]=sum_k p_k E[R_net|Y=k, training], with signed TIMEOUT returns. All class means include the simulator's assumed spread/slippage/commission; subtracting the same costs again would double count. These unconditional training class means are a rough diagnostic, not a learned conditional return distribution or an EV lower bound. No-trade remains required without validated positive net expectancy.

The inherited research protocol cites Sullivan, Timmermann and White, [Data-Snooping, Technical Trading Rule Performance, and the Bootstrap](https://doi.org/10.1111/0022-1082.00163), and Politis and Romano, [The Stationary Bootstrap](https://doi.org/10.1080/01621459.1994.10476870). These references were inherited from the repository, not re-read in full this session. The current implementation uses fixed calendar-block resampling, not a stationary-bootstrap implementation. One- and seven-day descriptive intervals address some local dependence under assumptions, do not correct the historical universe of tried strategies and cannot validate an edge under structural breaks. Simultaneous patterns stay together at time boundaries; overlapping events never become a portfolio equity curve.

## ONNX deployment contract

[Official MQL5 OnnxRun documentation](https://www.mql5.com/en/docs/onnx/onnxrun) was retrieved on 2026-11-26. It requires an ONNX session handle, runtime flags, matching inputs/outputs and error handling; the example sets input/output shapes and converts to float tensors. A successful run must be checked and a failed run must return NO TRADE. Model compatibility cannot be inferred from a Python-only forward pass.

The local MetaEditor compiled the inherited closed-bar exporter with zero errors/warnings on 2026-11-26. That is a compiler check only. No trained ONNX model, ONNX runtime parity, Python/MQL5 golden inference, real-tick test, demo forward test or executable trading EA was produced. Those gates remain closed after the negative baseline experiment.

## Web review — 2026-11-30

The primary pages below were retrieved in this session. They support engineering
choices for [M5-EPISODE-001](../../docs/M5_EPISODE_PROTOCOL.md), not profitability.
The report distinguishes documentation, paper abstracts and actual acquired data.

| Primary source and reviewed scope | Applied decision | Limit of the evidence |
| --- | --- | --- |
| [scikit-learn common pitfalls](https://scikit-learn.org/stable/common_pitfalls.html), data leakage and preprocessing sections | Fit scalers, class frequencies, returns and model weights on training only; fit temperature on a separate chronological segment | The implementation is NumPy, not a claimed scikit-learn execution or numerical parity test |
| [TimeSeriesSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html), time ordering, equally spaced samples and `gap` | Use explicit UTC windows and purge complete time horizons for irregular pattern events | Row-count `gap` is not a substitute for actual label-time purging; events are not equally spaced |
| [scaling strategies](https://scikit-learn.org/stable/computing/scaling_strategies.html), out-of-core discussion | Separate streaming instances, feature extraction and incremental learning; implement bounded-memory ingestion/hash/profile now | Label building, normalization arrays and full-batch training remain in RAM; this is not an out-of-core training implementation |
| [ECB reference-rate policy](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html), publication and usage description; [actual historical XML endpoint](https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml) downloaded through Windows HTTPS | Keep information-only rates separate from broker prices; attach conservative completed retrieval/import availability to every record | Approximate 16:00 CET publication does not prove a vintage or revision history. Today's download cannot supply historical as-of features |
| [Guo et al., ICML 2017](https://proceedings.mlr.press/v70/guo17a.html), paper landing page and abstract re-read | Retain separate temperature calibration and raw/calibrated scores | Image/document findings do not establish financial reliability, especially with only 0–2 TIMEOUT calibration examples per fold |
| [Grinsztajn, Oyallon and Varoquaux (2022)](https://arxiv.org/abs/2207.08815), paper landing page and abstract | Require matched simple references before larger neural architectures; a tree baseline would need a separately registered trial | Their heterogeneous tabular benchmark is not an FX experiment and does not establish a profitable tree model here |
| [PyTorch 2.15 reproducibility notes](https://docs.pytorch.org/docs/2.15/notes/randomness.html), reproducibility/seed discussion | Retain environment, seeds and code/input hashes; plan device/runtime-specific evidence before any future PyTorch migration | Stable URL first returned a redirect; the versioned page was then read. Fixed seeds do not guarantee identical results across releases or CPU/GPU. PyTorch was neither installed nor trained |
| [MQL5 copy_rates_range](https://www.mql5.com/en/docs/python_metatrader5/mt5copyratesrange_py), UTC and available-history contract | Retain UTC metadata, observed counts/bounds and source hashes rather than assuming a requested span is present | A source hash establishes local identity, not independent broker authenticity or order execution quality |

Acquisition limitations: the web reader could not open the XML content type.
Python HTTPS then failed certificate-chain validation; certificate verification
was not disabled. Windows `Invoke-WebRequest` successfully saved the raw XML,
which the importer validated and normalized. Its manifest honestly records local
import, `resolved_url: null`, absent HTTP headers and current availability; the
network command and hashes are in the implementation report. The SSRN page for
*The Probability of Backtest Overfitting* returned HTTP 403, so it was not treated
as newly reviewed evidence. Inherited references above retain their original
review status. No external paper's backtest returns are used as project results.
