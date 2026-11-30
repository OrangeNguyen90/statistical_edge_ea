# Audit yêu cầu nâng cấp — 2026-11-30

Kết luận đầu vào: **NO VALIDATED EDGE / NO TRADE**, SIGNAL ONLY. Audit cấu trúc,
entry points, code dữ liệu/pattern/backtest/ML/risk, các protocol và báo cáo
kế thừa; không phải chứng nhận từng dòng mã hoặc audit bảo mật độc lập.
Snapshot trước sửa: `runtime/snapshots/inherited_master_20261130.bundle`,
đã được `git bundle verify` xác nhận, chứa lịch sử đến `965eced`.

## Đối chiếu yêu cầu A–I với bằng chứng có thật

| Phần | Hiện trạng kế thừa | Thiếu / điều kiện thực hiện |
| --- | --- | --- |
| A1 mùa vụ | Chưa có lịch sử hàng hóa 5–20 năm | Giá từng hợp đồng, lịch phiên, roll/vintage; không suy từ EURUSD 15 tháng |
| A2 cấu trúc đa khung | 10 detector, hướng MA10/20, context D1/H4/H1/M15 | MA bias không phải BOS/MSS; thiếu MN1/W1, swing-confirmation và PD lifecycle |
| A3 COT | Chưa tích hợp vào package này; dự án liên quan có raw và schema | Snapshot có revision/availability, group/family/scope riêng; không dùng report date làm release |
| A4 OI | Không có exchange daily OI trong pipeline | COT là weekly aggregate; không thay bằng tick volume, không suy hướng dòng tiền |
| A5 PD matrix | Detector FVG ba nến | Chưa có OB/IFVG/breaker/mitigation/BPR, retest và xác suất lịch sử |
| A6 ranking | Chỉ dữ liệu broker EURUSD | Cần nhiều hàng hóa, return basis và lịch đồng bộ; thứ hạng momentum chưa phải EV |
| A7 IPDA | Chưa có module chuyên biệt | Range quá khứ là giả thuyết giá; không gọi là thuật toán ngân hàng |
| A8–9 macro/SMT | ECB snapshot có thời điểm nhập, chưa dùng train | Thiếu DXY, yields, commodity prices và vintage; không suy nhân quả từ correlation |
| B1–2 bias/scanner | Hướng context đơn giản | Chưa có commodity universe hoặc forecast EV đã kiểm chứng |
| B3–4 news/killzone | Chưa có archive lịch tin | Cần scheduled/actual/revised timestamps; lịch session/DST riêng |
| B5–8 DXY/profiles/SMT | Chưa có DXY | Tất cả weekday/profile/SMT là giả thuyết; không hard-code |
| B9–10 deviation/session | ATR14 đã có | ADR, sigma và ICT projection khác nhau; neo open thiếu giá phải unavailable |
| B11 entry | Pattern candidates với next-open policy | Chưa có chuỗi Sweep→MSS→FVG/OB→retracement hoặc structural stop |
| C ML/DL | Logistic, MLP NumPy hai hidden layer, ba outcome, temperature | Đã có thử nghiệm thật âm; chưa cây/sequence/multi-branch/stacking/return-risk heads |
| D decision | Evidence/risk checks, execution luôn false | Chưa có complete seven-layer dashboard/decision integration |
| E risk | Risk độc lập, persistent halt, sizing exact | Default 0,5%/trade, tổng 1%, ngày 2%, tuần 4%, DD 8%; giữ mức tổng bảo thủ hơn đề xuất 2% |
| F kiểm chứng | Purge horizon, embargo, monthly windows, bootstrap, cost scenarios | Chưa cross-market, multiplicity adjustment, portfolio backtest, ruin/CVaR hoặc demo |
| G MT5 | Script xuất nến đã compile trong phiên trước | Chưa dashboard tín hiệu, EA, ONNX hay Python/MQL5 golden test |
| H hạ tầng | Package src, standard library + optional NumPy/MT5 | Giữ layout; PostgreSQL/Parquet/PyTorch chỉ thêm khi có nhu cầu và evidence |
| I nghiệm thu | Registry/log/report, full unittest | Không được coi toàn bộ EA hoàn tất chỉ vì adapter hoặc test qua |

## Kết quả nghiên cứu kế thừa cần giữ

- M5-COND-001: 19.978 development evaluation events; frequency tốt hơn cả ba
  learned variants; EV-selected outcomes âm. Events chồng lấn không là portfolio.
- M5-EPISODE-001: 723 decisions chấm được; tháng 2 thiếu lớp TIMEOUT calibration.
  Logistic calibrated Brier 0,391809, frequency 0,375716; 26 decisions chọn có
  mean assumed net R −0,537763. Cổng sơ bộ fail 4/4; MLP mới không chạy.
- 100 unittest nền qua trong 10,473 giây. PowerShell gói stderr qua Tee trả
  exit 1 dù unittest báo OK; lần kiểm thử cuối sẽ kiểm trực tiếp process exit.
- Mọi lịch sử đã xem là development. Chi phí vẫn là giả định, không là broker
  verified costs. Không có bằng chứng để chuyển sang neural architecture lớn.

## Nguồn liên quan đã kiểm tra chỉ đọc

`global_futures_oi`: README, ingestion/cot schema, raw file inventory và header
`FinFutYY.txt`. Có COTObservation append-only với observed_at/checksum; dashboard
projection/upsert không thay thế revision history. CSV comparison 20/40 ngày
không chứa availability đủ để backtest. Không truy cập database/credentials.

`crawl_data_finance`: CFTC collector/schema và fixture provenance. Các tệp CSV
fixture chỉ chứa hai dòng mẫu định dạng; không dùng làm corpus huấn luyện.

Trang CFTC chính thức về [COT](https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm)
và [Disaggregated explanatory notes](https://www.cftc.gov/MarketReports/CommitmentsofTraders/DisaggregatedExplanatoryNotes/index.htm)
đã được đọc bằng browser: Legacy commercial/non-commercial khác bốn nhóm
Disaggregated; có futures-only và combined; observation của COT là Tuesday OI.
Trang giải thích không xác thực publication timestamp của từng dòng raw.
Không tải dữ liệu trả phí, vượt paywall hoặc tự gán Friday release.

Thứ tự triển khai: [giao thức nguồn và feature](../docs/MASTER_UPGRADE_PROTOCOL.md),
sau đó kiểm thử/nhập dữ liệu thật/ghi báo cáo; các giai đoạn phụ thuộc evidence
được ghi rõ là chưa đủ điều kiện, không tạo module rỗng để đánh dấu hoàn thành.
