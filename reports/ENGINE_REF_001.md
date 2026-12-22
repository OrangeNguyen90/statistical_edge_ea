# ENGINE-REF-001 | 2026-12-22

Snapshot b44bd11. Read-only sibling ict_engine_ea HEAD 8d45e119f07678c3720554afec11d5dbd9a2451e;
Include/ICTEarlyStop.mqh SHA256 D21EBBC419B1550F05B08DE08CA0F8A9D5B15F04435DF77EC18B34A00A27E019.
Local EdgeStop.mqh SHA256 61DF59E75ABE3031E04858B235B504152D8ACCC4AA97E71420E0C7542D663239.
Reused consensus window, not the sweep-to-reclaim detector or an execution bridge.
With InpShowConfluence=true the observer shows the proxy on WATCH/FILTERED
at UTC close T, using opens T-3d, T-2d, T-d (d=300 or 900 seconds).
No labels or forecast horizon. Current symbol metadata is not historical evidence.
Long: below lowest low; short: above highest high plus closing spread proxy.
Outward tick rounding and stop floor relative to close do not ensure executable
distance at a later quote. Missing metadata, discontinuity or unknown short spread:
N/A. Display only; journal contract unchanged. No position protection.

## Deep learning decision
The [PatchTST paper](https://arxiv.org/abs/2211.14730) and
[repository identified via GitHub MCP](https://github.com/yuqinie98/PatchTST)
address sequence forecasting, not profitability. Independent channel encoding
does not explicitly model the interaction of higher-frame direction and lower-frame
reaction. Repeating higher-frame values on M5 can inflate apparent sample size.
The 128 observer records include only two WATCH cases, not labeled training data.
M5-COND-001 (19,978 events) failed the frequency comparison; M5-EPISODE-001
(723 decisions) failed the logistic gate. No neural promotion. Before any new trial
register matched events, fixed costs and horizon, mask stale higher frames,
purge planned horizons, separate fit/calibration and compare paired net R and
calibration against frequency/logistic by month. Require verified ticks, costs,
prospective evidence, independent loss caps, parity and demo before automation.
MQL5 web documentation returned 403; not used as evidence.

## Verification (PowerShell)
~~~powershell
$env:PYTHONPATH='src'; & 'e:\Project\ict_statistical_edge_ea\.venv\Scripts\python.exe' -m unittest discover -s tests -p test_unified_signal.py; & 'e:\Project\ict_statistical_edge_ea\.venv\Scripts\python.exe' -m unittest discover -s tests
foreach($file in 'mql5/Experts/ICT_MTF_Observer.mq5','tests/mql5/TestUnifiedSignal.mq5'){ $path=(Resolve-Path $file).Path; $log="$PWD\$([IO.Path]::GetFileNameWithoutExtension($path)).engine.log"; Start-Process -FilePath 'C:\Program Files\MetaTrader 5\MetaEditor64.exe' -ArgumentList "/compile:`"$path`" /log:`"$log`"" -WindowStyle Hidden -Wait; Get-Content $log -Tail 5 }
~~~
8 focused and 193 total passed. Both compilations clean. Five added artificial
MQL assertions compiled only. No MQL runtime, golden comparison, new market
training, broker backtest, forward run, deployment or orders.
