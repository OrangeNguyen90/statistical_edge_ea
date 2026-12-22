# ICT Confluence Zone Engine — nghiên cứu và phạm vi triển khai

Ngày 06/12/2026. Kết luận dự án: **NO VALIDATED EDGE / NO TRADE**.
Bản nâng cấp có một EA quan sát tích hợp, cảnh báo WATCH và bộ lọc phản ứng
nến đóng. Đây chưa phải EA giao dịch đã được nghiệm thu theo toàn bộ 14
đầu ra của prompt. Không có xác suất thắng hoặc lợi nhuận mới được xác nhận.

## 1. Nguồn và mức độ xác minh

Đã mở các nguồn gốc dưới đây trong phiên làm việc. Phạm vi đọc được ghi riêng
để không biến việc tìm thấy một URL thành xác minh đầy đủ lý thuyết.

| Nguồn | Phạm vi thực sự kiểm tra | Kết luận sử dụng |
| --- | --- | --- |
| Michael J. Huddleston, [2022 ICT Mentorship Episode 6](https://www.youtube.com/watch?v=Bkt8B3kLATQ) | Kết quả tìm kiếm xác nhận tiêu đề/kênh; trang mở không cung cấp transcript | Không gán timestamp hoặc tuyên bố các công thức dưới đây là nguyên bản ICT; rà soát bài giảng 2016–2024 vẫn chưa hoàn tất |
| Cont, Kukanov, Stoikov, [The Price Impact of Order Book Events](https://arxiv.org/abs/1011.6402), bản v3; JFE 2014, 12(1), 47–88 | Trang tác giả, abstract, thông tin công bố | Nghiên cứu dùng sự kiện sổ lệnh và NYSE TAQ của 50 cổ phiếu. Không thể suy ra lượng lệnh tổ chức hoặc stop từ FVG trên OHLC Forex |
| Bailey, Borwein, López de Prado, Zhu, [The Probability of Backtest Overfitting](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf), bản tác giả 27/02/2015 | PDF, abstract và phần mở đầu | Thử nhiều cấu hình rồi chọn cấu hình đẹp tạo rủi ro chọn mẫu. Cần lưu mọi thử nghiệm; không có PBO của dự án được tính trong đợt này |
| Guo et al., [On Calibration of Modern Neural Networks](https://proceedings.mlr.press/v70/guo17a.html), ICML 2017 | Abstract và thông tin bài báo | Xác suất cần calibration riêng; kết quả trên ảnh/văn bản không chứng minh calibration cho sự kiện thị trường phụ thuộc nhau |
| Grinsztajn, Oyallon, Varoquaux, [Why do tree-based models still outperform deep learning on tabular data?](https://arxiv.org/abs/2207.08815), 2022 | Abstract và mô tả benchmark | Có lý do kiểm tra baseline bảng dữ liệu trước mạng chuỗi. Benchmark đó không chứng minh mô hình cây sinh lời trong Forex |
| MetaQuotes, [Platform Start](https://www.metatrader5.com/en/terminal/help/start_advanced/start), mục StartUp | Cấu hình portable, script, tham số và tự đóng | Dùng runtime riêng để kiểm chứng số học MQL5; không cần thay cấu hình tài khoản đang sử dụng |

Phân loại hiện tại: các công thức và ngưỡng trong engine là **Quantitative
Definition / Research Hypothesis**. Phản ứng nến được **tái sử dụng từ mã
nguồn dự án**, không phải trích dẫn học thuật. Chưa có mô hình CZ nào đạt
**Empirically Validated**. Cách diễn giải cộng đồng không được nâng thành
**ICT Original Concept** khi thiếu bài giảng và đoạn thời gian đã kiểm tra.

## 2. Định nghĩa vận hành và thời điểm khả dụng

Đặt OHLC của nến đã đóng là Oᵢ,Hᵢ,Lᵢ,Cᵢ; tᵢ là thời điểm mở, Δ là độ dài
khung. ATR tại nến i là trung bình 14 true ranges **trước** i. Swing nghiêm
ngặt cần 2 nến trái và 2 nến phải; chỉ khả dụng sau khi nến phải thứ hai đóng.
Các ngưỡng dưới đây đã được cố định trước audit, chưa tối ưu theo kết quả.

| Thành phần | Biên và điều kiện thực thi | Khả dụng / giới hạn |
| --- | --- | --- |
| FVG tăng/giảm | [Hᵢ₋₂,Lᵢ] / [Hᵢ,Lᵢ₋₂], độ rộng ≥0,05 ATR trễ | Đóng nến i; không sử dụng phần OHLC nến chưa đóng |
| Displacement | Thân theo hướng ≥1 ATR trễ, vị trí đóng theo hướng ≥75% range | Đóng nến; điều kiện định lượng, không suy ra nguồn lệnh |
| OB | Full wick của nến đối hướng gần nhất trong 10 nến trước; displacement, phá swing đã biết ở lúc mở và FVG cùng hướng phải đồng thời xác nhận | Xác nhận ở nến break/FVG, không ở nến nguồn OB; loại nếu đã đóng xuyên trước xác nhận |
| IFVG | Giữ biên FVG, đảo hướng khi giá đóng xuyên biên xa | Chỉ tạo tại lần đóng vô hiệu hóa |
| Breaker | OB thất bại và có structural break đối hướng tại thời điểm đó | Không tự động là Unicorn |
| BPR | Phần giao dương của hai FVG đối hướng; hướng theo FVG mới | FVG cũ chưa hết hạn; có thể đã invalidated; không tạo BPR đệ quy |
| OTE | Tăng: [H−0,79R,H−0,62R]; giảm: [L+0,62R,L+0,79R], R=H−L | Cặp swing xác nhận HH/HL hoặc LH/LL, đúng thứ tự thời gian; đổi cặp tạo ID mới |
| EQ / CE / MT | Trung điểm range / FVG / OB | Mức giá tham chiếu, không tự thành tín hiệu |
| Old high/low | Swing xác nhận gần nhất; đánh dấu taken khi extreme sau đó vượt nghiêm ngặt | Proxy thanh khoản OHLC, không phải lượng stop hoặc sổ lệnh |

Mitigation Block, Rejection Block riêng, Liquidity Void, Volume Imbalance,
Opening Gap và NWOG/NDOG chưa có detector trong phiên bản này. Không gán tên
khác cho FVG/OB để giả vờ đã hoàn thành. Các thành phần này cần định nghĩa
nguồn, quy tắc xác nhận và đăng ký thử nghiệm riêng. Khoảng trống mở phiên
còn cần lịch phiên và thời gian broker đã được xác minh.

Với các khoảng Zⱼ=[lⱼ,uⱼ], phần giao có l*=max(lⱼ), u*=min(uⱼ).
u*>l* là vùng; u*=l* là LEVEL; u*<l* không có phần giao. IoU bằng độ dài
giao chia độ dài **hợp thực**, overlap coefficient chia độ rộng nhỏ nhất.
Khoảng cách chuẩn hóa là max(l*−u*,0)/ATR. NESTED yêu cầu có một khoảng
nằm trong tất cả khoảng còn lại. PROXIMITY ≤0,10 ATR được lưu riêng, không
vẽ như giao thật. Một chuỗi các cặp giao nhau không chứng minh giao toàn cục.

Các khung mặc định: M5/H1/D1 và M15/H4/D1; 240 nến đã đóng mỗi khung.
M1/M30/H1/H4 làm LTF và W1/MN1 trong engine hợp lưu chưa được hỗ trợ đầy đủ.
Không giả lập tháng bằng số ngày cố định. Context theo hướng, SMT và thời
gian là điều kiện riêng, không mặc nhiên có biên khoảng giá.

## 3. Vòng đời và phụ thuộc thông tin

WAITING_RETEST bắt đầu sau xác nhận. Chỉ nến đóng tiếp theo mới gây TOUCHED,
PARTIALLY_MITIGATED hoặc FULLY_MITIGATED. Đóng xuyên biên xa có ưu tiên
INVALIDATED; khoảng trống xuyên biên vẫn vô hiệu hóa dù không có overlap.
Hết 60 chu kỳ khung theo thời gian thực là EXPIRED. Vùng full không trở lại
candidate; invalid/expired không sống lại. Lưu thời điểm origin, confirmed,
updated, first touch, full fill, invalidation và expiry. Đây là snapshot cửa sổ
quan sát, không phải kho vòng đời vô hạn; nhật ký giữ các quan sát đã ghi.

OB, FVG và displacement từ cùng một nhịp dùng event group để biểu thị phụ
thuộc nguồn. Số nhóm không chứng minh độc lập thống kê. Hàm điểm nghiên cứu
20/20/20/10/15/10/5 đòi đủ bảy nhóm; thiếu nhóm trả N/A, không tái phân bổ
trọng số. Điểm 85 không có nghĩa xác suất thắng 85%; score không phát lệnh.

## 4. Ma trận CZ01–CZ15

“Có hình học” chỉ nói về khoảng giá, chưa xác nhận toàn bộ mô hình hoặc hiệu quả.

| Mã | Tổ hợp | Phạm vi hiện tại |
| --- | --- | --- |
| CZ01 | OB + FVG | Có hình học/lifecycle |
| CZ02 | OB + OTE | Có hình học/lifecycle |
| CZ03 | FVG + OTE | Có hình học/lifecycle |
| CZ04 | OB + FVG + OTE | Có giao toàn cục ba vùng |
| CZ05 | Breaker + FVG | Có hình học; chưa xác minh Unicorn |
| CZ06 | Breaker + IFVG | Có hình học |
| CZ07 | Rejection + Sweep | Chưa có detector/sequencing riêng |
| CZ08 | BPR + OB | Có hình học |
| CZ09 | BPR + Premium/Discount | Có BPR và công thức vị trí; chưa có model riêng |
| CZ10 | HTF OB + MTF FVG + LTF MSS | Có hai loại vùng; chưa có chuỗi MSS đầy đủ |
| CZ11 | HTF FVG + Sweep + SMT | Chưa có dữ liệu SMT đồng bộ/chuỗi riêng |
| CZ12 | Sweep + Displacement + FVG | Có thành phần; chưa có state machine thứ tự riêng |
| CZ13 | Opening Gap + PD | Chưa triển khai opening-gap model |
| CZ14 | SMT + Breaker | Có breaker; SMT chưa qualified |
| CZ15 | HTF + OTE + Sweep + MSS + FVG | Có thành phần; chưa hoàn thiện chuỗi reversal |

Không xếp hạng các tổ hợp bằng số lần xuất hiện, điểm chủ quan hoặc ví dụ đẹp.

## 5. Tín hiệu sớm và tín hiệu chọn lọc

WATCH_BUY/SELL yêu cầu HTF và MTF đồng hướng, giao dương của ít nhất hai
khung đang active và giá đóng LTF cách vùng không quá 0,25 ATR. Đây là cảnh
báo sớm so với bước xác nhận, không phải dự báo trước khi nến đóng.

FILTERED_BUY/SELL thêm hướng LTF, phản ứng thân cùng hướng đóng vượt trung
điểm mà chưa xuyên toàn vùng, mọi xác nhận vùng/cấu trúc đã biết lúc mở nến,
và swing target HTF chưa taken còn nằm phía trước giá. Đây là giả thuyết
continuation-context reaction. Không gọi nó là reversal/sweep-MSS đầy đủ.

Nếu nhiều vùng hợp lệ, chọn khoảng cách nhỏ nhất rồi ID theo thứ tự từ điển;
đây là tie-break tái lập, không phải bảng xếp hạng chất lượng. Dashboard ghi
riêng trạng thái nghiên cứu và **Decision: NO TRADE**. Reference zone/target
không phải giá khớp; Entry/SL/TP/net RR và xác suất đều N/A khi chưa đủ bằng
chứng. Mặc định SIGNAL ONLY; không có nhánh gửi/sửa/đóng lệnh.

## 6. Machine learning và deep learning

Tái sử dụng pipeline có sẵn: WIN/LOSS/TIMEOUT, label horizon đầy đủ, scaler
trên train, calibration sau train, evaluation sau calibration, purge/embargo
và các sự kiện đồng thời cùng phân đoạn. [Gate mô hình entry](../src/ict_statistical_edge/entry_model.py)
khóa schema/candidate/policy; feature CZ không được nạp vào weights cũ.

[Nghiên cứu M5 trước](M5_CONDITIONAL_20261126.md) có 19.978 sự kiện đánh giá
development: các biến thể học máy kém frequency reference và các tập chọn
chẩn đoán có mean net R âm. [Nghiên cứu episode](IMPLEMENTATION_RESEARCH_20261130.md)
có 723 quyết định được chấm; gate không đạt nên không chạy MLP mới. Những
kết quả âm này được giữ, không thay bằng huấn luyện trên fixture để tuyên bố tốt.

Lộ trình nghiên cứu tiếp theo: cố định cơ chế entry/SL/TP/horizon/chi phí và
thời kỳ mới; so sánh no-trade, frequency, FVG/OB/OTE riêng, cấu trúc đơn giản,
ngẫu nhiên có điều kiện rồi logistic. Đăng ký tree/MLP như các trial riêng.
Chỉ xét LSTM/GRU/TCN/Transformer khi có dữ liệu chuỗi và baseline đủ bằng
chứng. Brier/log loss/reliability và CI theo block phải đi cùng expectancy
sau chi phí; không chọn mô hình chỉ vì win rate hoặc RR cao.

Trong đợt này **không chạy market training, broker backtest, walk-forward
hiệu suất, ONNX hay demo forward**. Golden replay là kiểm chứng phần mềm.
SMT, New York DST/news vintage, chi phí bid/ask/tick và dữ liệu đa thị trường
chưa đủ cho nghiệm thu. Không có bảng xếp hạng hoặc kết quả ngoài mẫu mới.

## 7. Kiến trúc, dữ liệu và tái lập

```mermaid
flowchart LR
  A[Broker OHLC + metadata hashes] --> B[Closed UTC windows]
  B --> C[Confluence zones + lifecycle]
  C --> D[HTF / MTF / LTF + geometry]
  D --> E[WATCH / FILTERED research signal]
  E --> F[One MQL5 observer + chart + immutable journals]
  D --> G[Versioned feature export]
  G --> H[Registered labels / baselines / calibration]
  H --> I[Evidence and independent risk gates]
  I --> J[NO TRADE until acceptance]
```

Xem [protocol đã đăng ký](../docs/UNIFIED_SIGNAL_PROTOCOL.md),
[định nghĩa hợp lưu](../docs/CONFLUENCE_PROTOCOL.md),
[mã audit và kiểm chứng](../src/ict_statistical_edge/confluence_audit.py) và
[hướng dẫn vận hành](../docs/UNIFIED_OBSERVER_GUIDE.md).
Kết quả chạy thực tế, provenance và các mục chưa nghiệm thu được ghi trong
[báo cáo triển khai](UNIFIED_IMPLEMENTATION_20261206.md).

**Cập nhật xác minh 2026-12-07:** CSV verifier MQL5 đã có 28.008 bản ghi,
nhưng comparator nghiêm ngặt thất bại với 2 bản ghi thiếu và 2 bản ghi thừa.
Do đó chưa có parity Python–MQL5. Log runtime đồng thời cho thấy terminal đã
đồng bộ tài khoản demo và báo “trading has been enabled”; không quan sát thấy
bằng chứng lệnh/fill, nhưng đây không phải môi trường ngoại tuyến sạch như mục
tiêu. Chi tiết và bước tiếp theo trong
[báo cáo triển khai](UNIFIED_IMPLEMENTATION_20261206.md).
