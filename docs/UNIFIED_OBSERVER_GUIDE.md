# Cài đặt và vận hành EA hợp lưu thống nhất

Phiên bản observer 1.20. **SIGNAL ONLY — NO VALIDATED EDGE / NO TRADE**.
EA này không gửi, sửa hoặc đóng lệnh, không thay thế Smart Risk Manager Pro.

## Một EA và các include

Biên dịch [ICT_MTF_Observer.mq5](../mql5/Experts/ICT_MTF_Observer.mq5).
Giữ nguyên quan hệ thư mục `Experts`, `Include`, `Scripts` trong gói mã nguồn:
EA dùng các include qua `../Include/`. Các include bắt buộc:

- [MTFObserverCore.mqh](../mql5/Include/MTFObserverCore.mqh).
- [ConfluenceZoneCore.mqh](../mql5/Include/ConfluenceZoneCore.mqh).
- [ConfluenceZoneDisplay.mqh](../mql5/Include/ConfluenceZoneDisplay.mqh).
- [UnifiedSignalCore.mqh](../mql5/Include/UnifiedSignalCore.mqh).

Trong một MT5 demo/kiểm chứng riêng, chép các file vào thư mục MQL5 tương
ứng rồi compile bằng MetaEditor. Không ghi đè phiên bản đang dùng mà chưa
lưu bản sao. Gắn **một** ICT_MTF_Observer vào chart; không cần chạy thêm hai
EA cũ để tạo tín hiệu mới. Các EA cũ không bị sửa hoặc cài lại trong đợt này.
Không bật Algo Trading cho mục đích sử dụng observer.

## Inputs

| Input | Thiết lập / ý nghĩa |
| --- | --- |
| InpMode | Giữ SIGNAL_ONLY; chọn auto/demo/live trả lỗi khởi tạo |
| InpBase | M5 hoặc M15; nên để trùng chart để dễ đọc |
| InpAutoObserverContexts | true: M5 dùng M15/H1/H4/D1, M15 dùng M30/H1/H4/D1 cho telemetry observer cũ |
| InpConfluenceAutoMapping | true: M5/H1/D1 hoặc M15/H4/D1 cho engine hợp lưu/tín hiệu |
| InpConfluenceMiddle / High | Chỉ dùng khi tắt auto; ba khung phải khác nhau, tăng dần và thuộc bộ M5/M15/H1/H4/D1 |
| InpShowConfluence | true để có zones và WATCH/FILTERED; false chỉ giữ observer cũ |
| InpServerUTCOffsetVerified | Mặc định false. Chỉ bật sau khi đã xác minh server timestamp so với UTC |
| InpServerUTCOffsetMinutes | Offset server−UTC; phải đúng cho cửa sổ lịch sử đang dùng, không tự sửa DST |
| InpMaxDelaySeconds | 120 mặc định; observation trễ hơn bị chặn |
| InpConfluenceObjectLimit | 2.000 mặc định; tới giới hạn ngừng thêm đối tượng, nhật ký vẫn lưu |

Cần 240 nến đóng mỗi khung hợp lưu; D1 vì vậy cần ít nhất 240 nến ngày
thực quan sát. M5/M15 có gap trong cửa sổ bị chặn; gap H1/H4/D1 được công
bố. Đồng hồ/offset, mất kết nối hoặc tick cũ khiến trạng thái hiện tại BLOCKED.
Với offset thay đổi theo mùa trong cửa sổ, không xác nhận đầu vào bằng một
offset cố định. Phải xử lý lịch sử/timezone phù hợp trước khi dùng.

## Đọc màn hình

- WATCH_BUY / WATCH_SELL: bối cảnh hai khung lớn và vùng giao đa khung ở gần.
- FILTERED_BUY / FILTERED_SELL: thêm phản ứng nến đóng, hướng LTF và target
  swing proxy chưa bị lấy. Đây vẫn là tín hiệu kỹ thuật nghiên cứu.
- NO_TRADE: không đủ bối cảnh/vùng gần; BLOCKED: dữ liệu hoặc nhật ký lỗi.
- `Decision: NO TRADE` luôn giữ nguyên. Không diễn giải FILTERED là lệnh mua bán.
- Reference zone/target là tham chiếu OHLC. Entry/SL/TP/net RR, P(win), CI,
  N và EV chưa có bằng chứng nên hiển thị N/A.
- Vùng xanh/đỏ theo hướng, xám là terminal state, vàng là giao thật. Proximity
  được ghi nhưng không vẽ thành giao thật. Các chữ WATCH/FILTERED nằm tại
  thời điểm nến đã đóng và ghi rõ research.

Các hình cũ vẫn là quan sát lịch sử khi dữ liệu hiện tại bị chặn hoặc EA bị
tháo. Không dùng chúng như tín hiệu hiện tại. Mỗi lần khởi động tạo nhật ký
và prefix đối tượng mới; không có bảo đảm dedup qua restart, không backfill
lịch sử như cảnh báo vừa phát. Cần quản lý các chart lịch sử để tránh chồng lớp.

## Nhật ký và tái lập

Trong `MQL5/Files`, observer tạo `ICT_observer_*.csv`,
`ICT_confluence_*.csv` và `ICT_unified_*.csv`. Chúng ghi UTC, trạng thái,
nguồn vùng, lý do và execution_allowed=0; không ghi thông tin đăng nhập.
Không gửi alert email/push bên ngoài. Lỗi ghi file ngừng tín hiệu và yêu cầu
kiểm tra/khởi động lại. Các log BLOCKED của lớp hợp lưu được lưu trong
nhật ký confluence; tín hiệu chỉ được ghi khi có snapshot hợp lệ.

Python trong workspace:

```powershell
$env:PYTHONPATH='src'
& .venv/Scripts/python.exe -m unittest discover -s tests -v
# Chọn một thư mục mới. Lệnh không cho ghi đè evidence cũ.
& .venv/Scripts/python.exe -m ict_statistical_edge.confluence_audit build --data-dir datasets/Exness-MT5Trial6/EURUSD --output-dir reports/generated/confluence_new
```

Audit tạo `audit.json` (snapshot và hashes), `features.csv` (hình học hợp lưu),
`expected.csv` (frame/zone/signal kỳ vọng) và `vectors.csv` (OHLC thực đã
chuẩn hóa UTC). Đây là dữ liệu development đã từng xem; không phải final holdout.

Để kiểm chứng MQL5, compile [VerifyConfluence.mq5](../mql5/Scripts/VerifyConfluence.mq5),
chép `vectors.csv` vào Files của terminal kiểm chứng dưới tên
`confluence_vectors.csv`. Chạy script với output mới `confluence_actual.csv`.
Giữ cả log có `status=COMPLETED` và file output thực; không chép expected thành actual.

```powershell
& .venv/Scripts/python.exe -m ict_statistical_edge.confluence_audit verify --directory reports/generated/confluence_new --actual <duong-dan-confluence_actual.csv>
```

Verifier từ chối sai code/hash/schema, thiếu/thừa/lặp record, số không hữu hạn
và sai lifecycle/tín hiệu. Sai số số thực tối đa được định nghĩa bằng
`isclose(rel_tol=1e-10, abs_tol=1e-12)`. So sánh CSV không tự xác thực nguồn
thực thi: cần giữ terminal log và binary hash. Strategy Tester trong observer
bị chặn để tránh nhầm server clock với UTC; offline golden script là công cụ
kiểm chứng kỹ thuật, không phải broker backtest.

## Nghiệm thu còn thiếu

Chưa có model CZ được huấn luyện/calibrate/OOS, chi phí tick/bid-ask được
kiểm chứng, net RR có thể thực thi, qualified SMT/news/session, demo forward
hoặc đầy đủ detector/sequence của 15 tổ hợp. Không bật giao dịch tự động bằng
cách đổi một input; chức năng đó không có trong bản phát hành này.
