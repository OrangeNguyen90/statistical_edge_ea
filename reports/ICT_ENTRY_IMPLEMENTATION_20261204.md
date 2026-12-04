# Kết quả triển khai bộ điều kiện vào lệnh ICT ngày 04 tháng 12 năm 2026

Đã triển khai phần Python của [ICT-ENTRY-001](../docs/ICT_ENTRY_PROTOCOL.md),
kiểm tra trên dữ liệu broker thật và đối chiếu lại kết quả lưu. **171 kiểm thử
qua; 0/256 thời điểm lấy mẫu qua toàn bộ điều kiện cấu trúc.** Đây là bằng
chứng phần mềm và tính khả dụng của điều kiện trong mẫu, chưa là bằng chứng
lợi nhuận. Quyết định giữ **NO VALIDATED EDGE / NO TRADE**, chế độ SIGNAL ONLY.

Đợt này tiếp tục hợp đồng được đăng ký ngày 02/12 và bản đối chiếu yêu cầu
[master audit](MASTER_AUDIT_20261130.md). Không có bản text mới đính kèm trong
lượt này để xác nhận thay đổi yêu cầu sau hợp đồng đó. Toàn bộ EA theo yêu cầu
master vẫn chưa hoàn tất.

## Chức năng đã thực hiện

[Entry adapter](../src/ict_statistical_edge/entry.py) kiểm tra chuỗi sau:

1. H4/H1: 120 nến đã đóng, swing strict với hai nến trái và hai nến phải;
   HH+HL hoặc LH+LL phải đồng hướng. BOS trên nến H1 mới nhất bắt buộc mặc định.
2. M15: 80 nến liên tục, FVG cùng hướng mới nhất còn nguyên, rộng ít nhất
   0,05 ATR H1. Touch, full fill và close xuyên biên đều loại vùng; FVG ngược
   hướng mới hơn không che vùng cùng hướng còn hợp lệ.
3. Trung điểm FVG nằm trong discount/premium của swing H1; cho phép đúng
   equilibrium theo quy tắc nguồn đã đăng ký.
4. M5: 21 nến liên tục; nến cuối sweep/reclaim mức D1 và đóng vượt high/low nến
   trước. Chạm bằng mức không được coi là vượt. Quét cả hai biên D1 bị loại.
5. Mức D1 phải khả dụng tại lúc nến trigger **mở**, và cùng mức đó dùng cho target;
   không đổi phiên ở thời điểm nến đóng qua nửa đêm.
6. Quote thật nằm từ signal đến observation, tuổi tối đa 10 giây; observation
   tối đa 120 giây sau signal. Giá phía thực thi phải ở trong FVG, spread đạt
   giới hạn, stop làm tròn ra ngoài, target bảo thủ, gross RR ít nhất 2;
   stop/freeze distance kiểm tra theo phía giá thoát lệnh.

ATR dùng trung bình đơn giản 14 true ranges, không khẳng định tương đương iATR
trong mã nguồn MQL. H1/H4 cho phép khoảng trống nhưng ghi số lượng; M5/M15
phải liên tục. Khoảng trống cuối tuần cũng có thể bị loại theo quy tắc này,
chưa được tự phân loại thành lỗi nguồn khi thiếu lịch phiên đã xác minh.
D1 ở đây là nến broker 24 giờ cố định, chưa chứng nhận lịch phiên/DST.

Mỗi kết quả giữ điều kiện đã qua, lý do dừng, thời điểm swing xác nhận,
availability và SHA-256 từng cửa sổ. API dừng trước OHLC của nến chưa đóng.
Giá vào/stop/target chỉ là hình học nghiên cứu; `execution_allowed=False`
trên cả quyết định và đánh giá xác suất. Risk engine độc lập chưa được nối
thành luồng gửi lệnh.

## ML và deep learning

[Feature packet](../src/ict_statistical_edge/entry.py) xuất 12 biến cố định:
hướng; ATR/close; range H1/ATR; độ rộng FVG/ATR; lệch equilibrium/ATR; tuổi FVG;
range M5/ATR; thân M5 có dấu/ATR; range D1/ATR; độ sâu sweep có dấu/ATR;
số khoảng trống H1 và H4. Các giá trị đều phải hữu hạn và có nguồn khả dụng
không muộn hơn signal. Quote sau signal không được ghi ngược thời gian thành
đặc trưng ML tại lúc đóng nến.

[Prediction gate](../src/ict_statistical_edge/entry_model.py) kiểm tra schema,
policy, candidate geometry, model/preprocessing/calibration/source hashes,
thứ tự WIN/LOSS/TIMEOUT, thời điểm fit và toàn bộ horizon dự kiến. Nhãn train
phải hoàn tất trước calibration; calibration phải hoàn tất trước fit; model
phải có trước signal. Thiếu hoặc không tương thích thì không nhận dự báo.
Hash và metadata xác định hợp đồng được khai báo, không tự chứng minh nguồn
xác thực, quá trình huấn luyện đúng hoặc xác suất đã calibrated.

UP/DOWN/FLAT là hướng giá, không tương đương biến cố chạm TP trước SL trong
một horizon cụ thể. Xác suất cần thuộc bài toán P(Y=k | x,c), trong đó c gắn
entry, stop, target và horizon. Việc gắn hash candidate chỉ kiểm tra danh tính;
mô hình tương lai vẫn cần đăng ký chính sách nhãn/chi phí và cách điều kiện hóa
geometry/quote. Bộ 12 biến cấu trúc hiện tại chưa phải mô hình dự báo hoàn chỉnh.

Với net return, công thức nghiên cứu là
E[R_net | x,c] = tổng_k P(Y=k | x,c) × E[R_net | Y=k,x,c].
Gross RR không cung cấp xác suất thắng; TIMEOUT có return riêng. Đợt này không
ước lượng các đại lượng đó. Nghiên cứu trước cho thấy baseline frequency tốt
hơn logistic/MLP; [M5-EPISODE](IMPLEMENTATION_RESEARCH_20261130.md) có Brier
logistic 0,391809 so với frequency 0,375716 và mean assumed net R của 26 lựa
chọn là −0,537763. Không có cơ sở từ kết quả đó để tăng kiến trúc deep learning.

Các [tài liệu phương pháp đã lưu](../research/literature/FOUNDATIONS.md)
về leakage, chronological splits, calibration và tabular neural benchmarks
được đối chiếu lại trong repository. Không có lượt web review mới hoặc kết quả
paper nào được dùng thay cho kết quả EURUSD. Không fit hoặc nối model mới;
những lần train ML/MLP nhỏ trong unittest chỉ kiểm tra phần mềm trên fixture giả.

## Audit trên dữ liệu thật

Chạy implementation `9f66f2b` sau đăng ký bổ sung `ba9cf49`, không đổi ngưỡng
sau khi thấy kết quả. 256 thời điểm cách đều theo chỉ số của 93.165 nến M5,
từ **2025-08-01 00:05 UTC đến 2026-10-30 21:00 UTC**. Cả năm tệp broker
giữ đúng hash metadata, tổng 134.431 dòng; lịch sử này vẫn là development.

| Điều kiện tích lũy | Số thời điểm qua |
| --- | ---: |
| Đủ và hợp lệ cả năm cửa sổ | 196 |
| H4/H1 đồng hướng | 35 |
| H1 BOS đúng hướng | 3 |
| FVG cùng hướng còn nguyên | 3 |
| Discount/premium phù hợp | 1 |
| Sweep D1 và trigger M5 hoàn chỉnh | 0 |

Lý do cuối cùng phân hoạch đủ 256: H4 thiếu nến 16, H4 stale 6, M15 không liên
tục 36, M5 không liên tục 2, cấu trúc chưa xác nhận 3, không đồng hướng 158,
chờ BOS 32, sai discount/premium 2, chờ sweep D1 1. Chỉ ghi lý do đầu tiên
không đạt theo thứ tự kiểm tra; không suy ra các điều kiện phía sau đều đạt.

Mẫu này không phải quét toàn bộ lịch sử, nên số 0 không chứng minh mọi nến đều
không có cơ hội. Không có quote lịch sử được tạo giả, không dựng nhãn/lệnh,
không tính win rate, equity, drawdown hoặc P&L. Không nới bộ lọc để ép sinh mẫu.

## Kiểm chứng và tái lập

Baseline 141 tests; thêm 30 tests gồm hai hướng, future unread suffix,
confirmation delay, boundary nửa đêm, FVG lifecycle, dual sweep, dữ liệu thiếu,
nonfinite/overflow, quote age, tick size, model/schema/target mismatch,
horizon/calibration, immutable output và tamper. Lượt cuối: **171 passed,
10,306 giây, exit 0**. Editor không báo lỗi trên các tệp Python thay đổi.

[Verifier](../scripts/verify_entry_audit.py) kiểm độc lập phép cộng số lượng và
hash, rồi replay cùng adapter: **MATCH 256 cases, 5 sources, 134.431 rows**.
Replay dùng chung code đã kiểm thử; không là triển khai thuật toán độc lập
hoặc Python/MQL golden comparison. Snapshot nguồn kế thừa và bảy tệp adapter
nguồn được giữ nguyên, hash đã kiểm tra khớp.

```powershell
$env:PYTHONPATH = 'src'
& .venv/Scripts/python.exe -m unittest discover -s tests -v
# Lệnh audit đã chạy; khi tái lập phải chọn tên output MỚI.
& .venv/Scripts/python.exe -m ict_statistical_edge.entry_audit --data-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/EURUSD_entry_audit_20261204.json
& .venv/Scripts/python.exe scripts/verify_entry_audit.py --report reports/generated/EURUSD_entry_audit_20261204.json --data-dir datasets/Exness-MT5Trial6/EURUSD
git diff --check
```

JSON gốc SHA-256:
`f93870c16e9c4c580be428221de4cb78eac3a1bceb23812530828c869a0555e8`.
Protocol SHA-256: `90f1c9dbd11c6984d08837f5cef5a1165e551f770a33a7e72a1862ab94abb954`.
Policy SHA-256: `5be9f50f7ae1b228e6cb93504a04c94707618be977e1796052fa40eeb83de990`.
Schema SHA-256: `ae112545cddfc8b82b846239e27a9e1497c56f0210e63935d3e5446fdaac8a9d`.
Source/code hashes và từng UTC boundary có trong JSON.

Không chạy mới market training/inference, broker Strategy Tester/backtest,
MQL5 compilation, ONNX, Python/MQL entry parity hoặc demo/live operation.
Entry counterpart MQL chưa được triển khai; observer MQL hiện hữu giữ nguyên.

## Cổng bằng chứng tiếp theo

Đăng ký riêng kế hoạch feasibility/thu thập candidate với quote thật, lịch
phiên/DST và bid/ask tick/cash costs đã xác minh. Chốt horizon, nhãn, cửa sổ
train/calibration/evaluation, số mẫu tối thiểu và ngân sách trial trước khi fit.
So sánh frequency/logistic và một baseline tabular đã đăng ký; chỉ mở MLP mới
khi có cải thiện ngoài mẫu và net expectancy đủ bằng chứng. Mẫu audit hiện tại
không đáp ứng điều kiện để bắt đầu trial đó.

Sau candidate được đóng băng còn cần period tương lai chưa xem, kiểm soát
multiple testing, execution/risk parity, MQL counterpart/golden execution và
demo forward validation. Chưa có kết quả cho phép xác nhận lợi nhuận tốt nhất
hoặc bật giao dịch tự động.
