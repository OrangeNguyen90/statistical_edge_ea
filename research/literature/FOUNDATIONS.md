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
