# ICT Edge Auto — ACCOUNT-001 | 22/12/2026

**Chưa xác nhận lợi thế. Không có tài khoản nào được kích hoạt khi biên dịch.**
Bản [Auto](../mql5/Experts/ICT_Edge_Auto.mq5) hỗ trợ đặt lệnh thực sự.
Bản [Tester](../mql5/Experts/ICT_Edge_Tester.mq5) chỉ mô phỏng.
Không dùng chung bộ tham số giữa hai bản. Nên kiểm tra demo trước khi cân nhắc vốn thật.

## Thiết lập cho từng tài khoản

1. Dùng tài khoản riêng, không có lệnh chờ hay vị thế. Sao chép bản đã biên dịch
   ICT_Edge_Auto.ex5 vào MQL5/Experts của đúng terminal; Refresh Navigator.
   Gắn lên biểu đồ mã cần kiểm tra. Không bật Algo Trading toàn terminal nếu còn
   EA khác chưa kiểm tra. Không cung cấp mật khẩu cho EA.
2. Chọn Mode=SIGNAL_ONLY. Nhập ExpectedLogin (số tài khoản), ExpectedServer
   (tên server chính xác), ExpectedSymbol (kể cả hậu tố). Xác minh giờ máy chủ
   trừ UTC theo phút, nhập ServerMinusUTCMinutes và bật VerifiedFixedUTCOffset.
   Phải kiểm tra lại khi đổi giờ mùa hè. Chỉ khởi tạo khi dữ liệu tài khoản đã đồng bộ.
3. Chỉ lần đầu, đặt InitializeRiskOnly=true trong SIGNAL_ONLY và kiểm tra
   Experts có thông báo "Risk ledger initialized". Bước này không gửi lệnh.
   Sau đó đặt lại false. Không khởi tạo lại nếu đã có sổ.
4. Điền RoundTripCostPerLot (tổng phí khứ hồi và dự phòng trượt giá cho một lot,
   theo tiền tài khoản), MaxSpreadPoints và DeviationPoints (point, không phải pip).
   Cả ba phải dương. Không có giá trị broker giả định. Chọn DEMO_AUTO cho demo
   hoặc LIVE_AUTO cho tài khoản thật; tài khoản contest bị từ chối.
   MT5, EA và broker đều phải cho phép giao dịch. Không chọn LIVE_AUTO để thử kết nối.
5. Xem Experts/Journal và Trade. Sau khởi động hoặc đứt dữ liệu, EA cần hai lần
   đánh giá M5 hợp lệ liên tiếp và một lần chuyển sang FILTERED_BUY/SELL.
   WATCH không đặt lệnh. Dữ liệu 240 nến đóng mỗi khung M5/H1/D1, M5 liên tục.
   Tín hiệu phải được xử lý trong 60 giây đầu kể từ khi nến đóng.
6. Để dừng gửi lệnh, tắt quyền giao dịch EA hoặc chuyển SIGNAL_ONLY. Việc đó
   **không đóng vị thế** và cũng dừng thoát lệnh do EA quản lý. Kiểm tra trực
   tiếp trạng thái vị thế cùng SL/TP tại broker trước khi đổi cấu hình hoặc tháo EA.

## Giới hạn và xử lý sự cố

- Tối đa một vị thế mới khi tài khoản trống. Chỉ FOK/IOC. SL ba nến, TP theo
  cấu trúc D1. Khối lượng dự kiến chịu lỗ 0,25% equity gồm dự phòng; khóa ngày khi
  equity giảm 1% từ lần quan sát đầu ngày UTC, khóa kéo dài khi giảm 3% từ đỉnh.
  Thời hạn 60 phút từ tín hiệu. EA chỉ kiểm tra khi có tick hợp lệ; không bảo đảm
  giá khớp hoặc mức lỗ. Nạp/rút tiền ảnh hưởng equity. Không có martingale/grid.
- Sổ nhị phân trong Terminal/Common/Files theo máy chủ, login và loại tài khoản.
  Không đồng bộ giữa máy/VPS. Chỉ chạy một bản trên một máy. Không xóa sổ để
  bỏ khóa. Nếu sổ lỗi, mất, lệnh chưa rõ kết quả, khớp một phần hoặc xung đột
  quyền sở hữu: kiểm tra Trade và History trực tiếp, đối soát vị thế, SL/TP và
  nhật ký trước khi khôi phục. Không có cơ chế tự gửi lại yêu cầu chưa rõ kết quả.
  Nếu mất kết nối, tắt quyền giao dịch hoặc có lỗi sổ, có thể phải quản lý thủ công.
- Không chạy kèm giao dịch tay hoặc EA khác, đặc biệt trên tài khoản netting.
  Khóa tệp không ngăn được một terminal khác trên máy khác giao dịch.
- Tham chiếu chính thức: [loại tài khoản](https://www.mql5.com/en/docs/constants/environment_state/accountinformation),
  [OrderSend](https://www.mql5.com/en/docs/trading/ordersend),
  [định danh vị thế](https://www.mql5.com/en/docs/constants/tradingconstants/positionproperties),
  [FileOpen](https://www.mql5.com/en/docs/files/fileopen).

## Kiểm chứng

Baseline 5773169309a15ff104cd885734553a3fa18ab88b. Không dùng dữ liệu thị trường mới.
Lần đầu tách mã chung, Tester thiếu biến loss; đã sửa. Lần cuối: Auto, Tester và
TestAccountLedger đều 0 lỗi, 0 cảnh báo. 6 kiểm tra tĩnh đạt; 199 kiểm thử Python đạt.
Script MQL dùng dữ liệu nhân tạo chỉ được biên dịch. Chưa chạy MT5 runtime, huấn luyện,
golden Python/MQL, backtest broker, demo forward hay live. Cần xác minh chi phí,
khớp lệnh trễ/một phần, khôi phục sau khởi động lại, chuyển tài khoản, khóa equity
và kết quả ngoài mẫu trước khi đánh giá khả năng sử dụng vốn thật.

~~~powershell
$env:PYTHONPATH='src'; & 'e:\Project\ict_statistical_edge_ea\.venv\Scripts\python.exe' -m unittest discover -s tests -p 'test_*boundary.py'; & 'e:\Project\ict_statistical_edge_ea\.venv\Scripts\python.exe' -m unittest discover -s tests
foreach($file in 'mql5/Experts/ICT_Edge_Auto.mq5','mql5/Experts/ICT_Edge_Tester.mq5','tests/mql5/TestAccountLedger.mq5'){ $path=(Resolve-Path $file).Path; $log="$PWD\runtime\verification\$([IO.Path]::GetFileNameWithoutExtension($path))_$(Get-Date -Format yyyyMMddHHmmssfff).log"; Start-Process -FilePath 'C:\Program Files\MetaTrader 5\MetaEditor64.exe' -ArgumentList "/compile:`"$path`" /log:`"$log`"" -WindowStyle Hidden -Wait; Select-String 'error|warning' $log; if(Select-String 'Result: 0 errors' $log -Quiet){ Get-FileHash ($path.Replace('.mq5','.ex5')) | Format-List Hash } }
~~~

SHA-256 (bản dựng cục bộ):

~~~
3411BFF73FF5ACCADDAF19F32EDA199E8B137CF4C8469727BB29055D0C0AC34E  ICT_Edge_Auto.mq5
B631E2F78154F0455286C46FA356C6830CA32B66ABE289E7A9D7AB3B2DB12083  ICT_Edge_Tester.mq5
433B13091BD3E3774E9949BBFF6850D7875AD51A06762E4BAA42300B042F59C2  AccountLedger.mqh
ACBC41679A79DF48D20983CF1757A9671C8AAAF316EA268C83B6B9B47202AE86  EdgePlan.mqh
490C477275ACD0812CDB09F0DA658EC6C2B5690478F6F62DFA72DE01F496B025  ICT_Edge_Auto.ex5
4A400E1C123CAC241A644D17EF6127D96DFA302EA87A46305FC0E9141E9F05A3  ICT_Edge_Tester.ex5
03942AF010350D2690F9BD77D9B709EAE169D3EA4D9A1A8F3260D91987BBEE81  TestAccountLedger.mq5
~~~
