# TESTER-001 — EA mô phỏng MT5

Mốc mã 9b45f20. Không cài vào terminal đang giao dịch. Dùng Strategy Tester
độc lập, một mã, M5, Every tick based on real ticks, tắt optimization.
Chọn ICT_Edge_Tester, Mode=TESTER_AUTO. SIGNAL_ONLY không gửi lệnh.
Xác minh ServerMinusUTCMinutes (giờ máy chủ trừ UTC, phút), sau đó đặt
VerifiedFixedUTCOffset=true. Tách khoảng kiểm thử khi đổi DST.
Nhập MaxSpreadPoints và DeviationPoints theo point, RoundTripCostPerLot
theo tiền tài khoản cho một lot hai chiều (phí và dự phòng trượt giá).
Không suy đoán chi phí. Dự phòng dùng để tính khối lượng, không trừ trực tiếp
khỏi P&L của MT5. Kiểm tra riêng phí của tester. Giá trị 0 chặn mô phỏng.

Yêu cầu 240 nến đóng mỗi khung M5/H1/D1, M5 liên tục. Chỉ xét lần chuyển
sang FILTERED_BUY/SELL, không vào lại khi tín hiệu giữ nguyên. WATCH chỉ theo dõi.
SL theo ENGINE-REF-001, TP theo đỉnh/đáy D1 còn hiệu lực. Thoát sau 60 phút
từ mốc tín hiệu hoặc khi khóa rủi ro, ở tick hợp lệ tiếp theo. Chỉ FOK/IOC.
Một vị thế. Rủi ro dự kiến 0,25%, khóa ngày ở mức giảm 1% so với equity
tick đầu ngày UTC, khóa lượt chạy ở mức giảm 3% từ đỉnh. Trạng thái chỉ
tồn tại trong lượt tester. Không đảm bảo mức lỗ tối đa khi gap hoặc lỗi thoát.
Kiểm tra Journal nếu thấy EXIT NOT CONFIRMED; không coi yêu cầu là khớp lệnh.

## Verification 2026-12-22
195 Python tests passed including 2 static containment checks. First build had
one precedence warning, corrected. Final EA and artificial risk script compiled
0 errors / 0 warnings. EA SHA256 D8F79A7309CFCAB8559EF691D2B5BF05B72E12C75A142E63D162CB6052115BB7.
No MQL runtime, training, broker backtest, parity, demo or live execution.
Do not reuse the synchronized terminal described in UNIFIED_IMPLEMENTATION_20261206.
Next: isolated runtime, verified costs/ticks, actual fill and exit checks,
golden comparison and prospective evaluation. NO VALIDATED EDGE / NO TRADE.
[OrderCalcProfit](https://www.mql5.com/en/docs/trading/ordercalcprofit) |
[OrderSend](https://www.mql5.com/en/docs/trading/ordersend)

~~~powershell
$env:PYTHONPATH='src'; & 'e:\Project\ict_statistical_edge_ea\.venv\Scripts\python.exe' -m unittest discover -s tests -p test_tester_boundary.py; & 'e:\Project\ict_statistical_edge_ea\.venv\Scripts\python.exe' -m unittest discover -s tests
foreach($file in 'mql5/Experts/ICT_Edge_Tester.mq5','tests/mql5/TestTesterRisk.mq5'){ $path=(Resolve-Path $file).Path; $log="$PWD\runtime\verification\$([IO.Path]::GetFileNameWithoutExtension($path))_$(Get-Date -Format yyyyMMddHHmmssfff).log"; Start-Process -FilePath 'C:\Program Files\MetaTrader 5\MetaEditor64.exe' -ArgumentList "/compile:`"$path`" /log:`"$log`"" -WindowStyle Hidden -Wait; Select-String 'error|warning' $log; Get-FileHash ($path.Replace('.mq5','.ex5')) | Format-List Hash }
~~~
