# Nghiên cứu mở rộng dữ liệu và ML: chưa đạt điều kiện dùng deep learning

Ngày 2026-11-30 · Triển khai và kiểm thử trong kho dự án · SIGNAL ONLY

## Tóm tắt kết quả

Đã triển khai bộ đọc/kiểm tra CSV theo luồng, snapshot tỷ giá ECB có truy vết
thời điểm khả dụng, lịch cơ hội M5 không chồng lấn và cổng kiểm tra trước khi
cho phép huấn luyện mạng neural. **100 test qua trong 7,117 giây** ở lần kiểm
tra cuối. Không có kết nối tài khoản MT5 hoặc gửi lệnh trong đợt này.

Thử nghiệm [M5-EPISODE-001][1] đã chạy trên dữ liệu broker thật đã lưu từ trước.
Trong 723 cơ hội có thể chấm điểm ở ba tháng phát triển, logistic sau hiệu
chuẩn có Brier **0,391809**, kém baseline tần suất **0,375716**. Chính sách chọn
26 cơ hội theo EV giả định có trung bình **−0,537763 R** sau chi phí mô phỏng.
Tháng 2 thiếu lớp TIMEOUT trong tập hiệu chuẩn nên không được gộp vào kết quả
mô hình. Đây là lịch sử phát triển đã được xem trước, không phải holdout mới.

Cổng sơ bộ tháng 11/2025 thất bại ở cả bốn điều kiện đã đăng ký. **Không chạy
huấn luyện neural mới, PyTorch hoặc kiến trúc deep learning lớn.** Kết quả vẫn
là **NO VALIDATED EDGE / NO TRADE**. Phần mềm nghiên cứu sẵn sàng trong phạm vi
đã kiểm tra; bằng chứng hiện tại không đủ để triển khai giao dịch.

## Dữ liệu thực tế và giới hạn của từng nguồn

Nguồn broker giữ nguyên năm CSV EURUSD của Exness-MT5Trial6, có 134.431 dòng
từ 2025-08-01 đến 2026-10-30 UTC. Tất cả hash, số dòng và biên thời gian khớp
metadata gốc; hash được kiểm lại sau khi chạy. Mẫu huấn luyện chỉ dùng nến
đóng đến 2026-05-01T00:00:00Z. Không thu thêm tick, sổ lệnh hoặc fill broker.

| Khung | Số dòng toàn tệp | Khoảng trống được ghi nhận | Cờ biên độ bất thường | Peak cấp phát Python khi quét, byte |
| --- | ---: | ---: | ---: | ---: |
| M5 | 93.165 | 104 | 49 | 60.460 |
| M15 | 31.091 | 67 | 16 | 55.792 |
| H1 | 7.773 | 67 | 8 | 55.405 |
| H4 | 2.011 | 67 | 0 | 55.365 |
| D1 | 391 | 65 | 0 | 47.008 |

Không thiếu trường spread và không có volume bằng 0 trong các tệp này.
Khoảng trống có thể bao gồm phiên đóng cửa; chưa có lịch giao dịch broker để
phân loại chắc chắn. Cờ outlier là phép so biên độ với trung vị 20 nến trước,
không chứng minh giá sai. Không xóa outlier, nội suy nến hoặc tự tạo dữ liệu.
Context D1 của mọi mẫu được chấp nhận có ít nhất một khoảng cách lịch trong
20 nến quan sát; vì vậy momentum HTF là theo nến quan sát, không phải thời gian
thị trường liên tục đã xác minh.

Nguồn bổ sung là [XML lịch sử tỷ giá tham chiếu ECB][2]: tải thực tế 8.234.678
byte, chuẩn hóa được **7.146** quan sát USD trên mỗi EUR, từ 1999-01-04 đến
2026-11-27. Quan sát cuối là **1,0957 USD/EUR**, phù hợp trang ECB đã đọc.
Đây là cùng một nguồn thượng nguồn, không phải hai nhà cung cấp độc lập.
[Chính sách ECB][3] cho biết tỷ giá chỉ phục vụ thông tin và thường công bố
khoảng 16:00 CET; không dùng chúng thay giá bid/ask, spread hoặc fill broker.

Python HTTPS báo thiếu chuỗi chứng chỉ; kiểm tra TLS không bị tắt. Lệnh HTTPS
của Windows tải được XML, sau đó nhập bằng bộ kiểm tra cục bộ. Manifest ghi
đúng là local import, URL yêu cầu, `resolved_url: null`, không có HTTP header
đã quan sát, hash raw/normalized và mốc khả dụng bảo thủ
**2026-11-30T03:02:22.091085+00:00**. Nguồn gốc tệp nhập không được manifest tự
xác thực độc lập. Kiểm tra as-of xác nhận snapshot không khả dụng tại cutoff
huấn luyện hoặc trước mốc nhập một microsecond. **Không đưa bất kỳ quan sát
ECB nào vào đặc trưng lịch sử của thử nghiệm này.** Chưa có vintage/release
archive đủ để thực hiện nghiên cứu macro kết hợp theo thời điểm lịch sử.

## Các phần đã triển khai

| Thành phần | Hành vi đã có và được kiểm tra |
| --- | --- |
| [Nhập dữ liệu](../src/ict_statistical_edge/data.py) | Iterator CSV nghiêm ngặt; phát hiện header trùng, hàng sai độ rộng, timestamp trùng/đảo thứ tự, giá không hữu hạn, sai symbol/khung; quét giữ 20 biên độ và băm SHA-256 theo khối 1 MiB |
| [Snapshot tham chiếu](../src/ict_statistical_edge/reference_data.py) | Tải endpoint ECB cố định hoặc nhập XML có sẵn; chuẩn hóa theo luồng; bảo toàn tệp raw; từ chối ngày tương lai/trùng, rate sai, hash sai, snapshot thiếu; truy vấn as-of và kiểm tra độ cũ |
| [Lịch cơ hội](../src/ict_statistical_edge/opportunities.py) | Chỉ giữ 21 nến khi lập lịch; chọn tín hiệu đồng thời theo thứ tự pattern cố định và hướng; giữ toàn bộ khoảng 2 giờ trước khi biết nhãn hoặc context hợp lệ |
| [Đánh giá xác suất](../src/ict_statistical_edge/conditional_evaluation.py) | Thêm baseline pattern/hướng chỉ học từ train; tùy chọn mô hình thực sự ngăn gọi bộ fit neural; giữ mặc định của lệnh thử nghiệm cũ |
| [Lệnh thử nghiệm](../src/ict_statistical_edge/opportunity_experiment.py) | Xác minh nguồn, đo quét dữ liệu, lập lịch trước gán nhãn, chạy cổng sơ bộ rồi đánh giá tháng; giữ hash/protocol/môi trường và từ chối ghi đè |
| [Đối soát kết quả](../scripts/verify_episode_report.py) | Kiểm hash dữ liệu/mã/protocol; tự tính lại phép gộp có trọng số, số mẫu, số chọn và cổng neural từ kết quả đã lưu; kiểm tra as-of ECB |

Quét M5 tốn 8,592 giây khi bật tracemalloc, peak 60.460 byte cấp phát Python
được theo dõi. Đây **không phải RSS của tiến trình hoặc bộ nhớ huấn luyện**.
Đã chuẩn bị phần nhập/quét cho tệp lớn hơn; chưa benchmark hàng triệu/tỷ dòng,
chưa triển khai kho tick phân tán hoặc huấn luyện ngoài RAM. Dataset đặc trưng,
nhãn và full-batch fit hiện vẫn nằm trong RAM.

## Thử nghiệm đã đăng ký và kết quả âm được giữ lại

Giao thức được commit tại `cca954c`. Trước lần lập lịch/fit đầu tiên, một bổ
sung khả thi tại `8f13c8e` giảm số mẫu tối thiểu mỗi lớp từ 20 xuống 1. Lý do
là các số đếm TIMEOUT hiếm trong kết quả M5-COND-001 đã có, không phải kết quả
của trial mới. Việc này cho phép chạy phần mềm nhưng không xác nhận độ tin cậy
hiệu chuẩn. Phần triển khai được commit tại `5980c3b` trước lần chạy broker.

Giữ nguyên stop 1 ATR, reward/risk 2, horizon 24 nến M5, slippage giả định
2 point mỗi phía, commission giả định 0,05 R khứ hồi và spread từ dữ liệu.
Nhãn OHLC mơ hồ gán LOSS; không suy ra thứ tự chạm thật. Scaler, trọng số,
tần suất và mean return chỉ dùng train. Nhiệt độ dùng 14 ngày hiệu chuẩn riêng;
purge toàn bộ horizon và embargo 2 giờ. Không tìm thêm ngưỡng sau kết quả.

Lịch có 2.231 quyết định từ 55.525 nến M5 đóng. Có 1.953 quyết định ghép được
nhãn/context; **278** quyết định thiếu điều kiện vẫn giữ reservation, không
được thay tín hiệu. Đã chặn 43.296 tín hiệu chồng lấn và loại 850 tín hiệu đồng
thời theo luật ưu tiên. Các số này mô tả đơn vị khác nhau; không cộng chúng
thành số giao dịch đã thực hiện.

### Cổng sơ bộ 2025-11-01 đến 2025-12-01 UTC

Train 439 mẫu; hiệu chuẩn 112 mẫu, chỉ 2 TIMEOUT; đánh giá 213 mẫu.

| Mô hình | Log loss ↓ | Brier ba lớp ↓ | Số chọn EV > 0 | Mean net R trong số chọn |
| --- | ---: | ---: | ---: | ---: |
| Tần suất toàn cục | 0,558275 | 0,324490 | 0 | Không có mẫu |
| Tần suất pattern/hướng | 0,610379 | 0,348976 | 22 | −0,303752 |
| Logistic thô | 0,717206 | 0,399903 | 22 | −0,292249 |
| Logistic sau hiệu chuẩn | 0,607561 | 0,338527 | 6 | −1,120144 |

Logistic không cải thiện ít nhất 1% ở cả hai điểm số so với baseline tốt hơn,
không đạt 100 cơ hội được chọn và không có mean net R dương. Cả bốn điều kiện
đều thất bại. MLP đăng ký có điều kiện được ghi **NOT RUN**; kết quả các tháng
sau không được dùng để đảo quyết định này.

### Các cửa sổ phát triển 2026-01-01 đến 2026-05-01 UTC

| Tháng UTC | Train | Hiệu chuẩn | TIMEOUT hiệu chuẩn | Cơ hội đánh giá | Tình trạng |
| --- | ---: | ---: | ---: | ---: | --- |
| 01/2026 | 908 | 96 | 1 | 237 | Đã chấm điểm |
| 02/2026 | 1.129 | 114 | 0 | 223 | INSUFFICIENT DATA; không fit/chấm mô hình |
| 03/2026 | 1.354 | 112 | 2 | 244 | Đã chấm điểm |
| 04/2026 | 1.598 | 109 | 2 | 242 | Đã chấm điểm |

Kết quả gộp dưới đây chỉ dùng **723** cơ hội trong ba tháng đủ lớp hiệu chuẩn:

| Mô hình | Log loss ↓ | Brier ba lớp ↓ | Số chọn EV > 0 | Mean net R trong số chọn |
| --- | ---: | ---: | ---: | ---: |
| Tần suất toàn cục | 0,638086 | 0,375716 | 0 | Không có mẫu |
| Tần suất pattern/hướng | 0,654512 | 0,385430 | 28 | −0,931635 |
| Logistic thô | 0,762721 | 0,432624 | 86 | −0,593781 |
| Logistic sau hiệu chuẩn | 0,689617 | 0,391809 | 26 | −0,537763 |

Baseline lấy mọi cơ hội trong cùng 723 mẫu có mean mô phỏng −0,510116 R.
Không giao dịch tương ứng 0 R theo định nghĩa; đó không phải thành tích thực
nghiệm. Có 946 nhãn hợp lệ trong cả bốn tháng, mean −0,502353 R, nhưng không
trộn 223 mẫu tháng 2 vào điểm mô hình chưa chạy. Một mẫu đánh giá tháng 1 có
nhãn ambiguous_stop; không thể coi OHLC là bằng chứng thứ tự tick.

Với 26 mẫu logistic sau hiệu chuẩn, khoảng bootstrap mô tả 95% theo block
1 ngày là [−0,980092; −0,041547] R; theo block 7 ngày là [−1,076460; 0,238154] R.
Mỗi cách dùng 1.000 lần lặp, seed 42. Kết quả nhạy với block; chỉ có 18 block
ngày và 7 block tuần không rỗng. Đây không phải điều chỉnh multiple testing,
chứng minh độc lập hay khoảng bảo đảm cho giao dịch tương lai.

## Kiểm thử và những việc chưa chạy

| Kiểm tra | Kết quả |
| --- | --- |
| Bộ unittest nền trước sửa | 82 test qua, 6,871 giây |
| Bộ mở rộng cuối cùng | 100 test qua, 7,117 giây; log cục bộ trong `runtime/verification/unittest_20261130.log` |
| Rò rỉ tương lai và ranh giới | Nến chưa đóng/suffix bị niêm phong; horizon/embargo; test label không fit scaler/temperature; lựa chọn cơ hội không dùng nhãn |
| Đường thiếu/mơ hồ và input sai | Gap sau tín hiệu vẫn giữ reservation; snapshot/hash/schema/time/NaN sai bị từ chối; giữ nhãn OHLC mơ hồ; không ghi đè báo cáo |
| Cổng neural | Test xác nhận lựa chọn logistic-only không gọi fit MLP; kết quả broker xác nhận cổng bị từ chối |
| Đối soát kết quả thật | Hash nguồn/mã/protocol khớp; phép gộp log loss/Brier/net R và dân số reliability khớp; as-of ECB khớp |
| Huấn luyện trên dữ liệu broker | Logistic NumPy: cửa sổ sơ bộ và ba cửa sổ tháng đủ dữ liệu; tháng 2 bị bỏ qua rõ ràng |
| Huấn luyện trên fixture | Logistic/MLP test bằng dữ liệu nhân tạo chỉ xác minh phần mềm; không là kết quả thị trường |
| Huấn luyện deep learning mới/PyTorch | Không chạy, do cổng sơ bộ thất bại; không cài dependency này |
| MT5 Strategy Tester/real-tick broker backtest | Không chạy; chỉ có mô phỏng OHLC bằng Python với chi phí giả định |
| MQL5 compile và Python/MQL5 golden parity | Không chạy mới; exporter đã compile 0 lỗi/0 warning ngày 2026-11-26; không có golden comparison |
| ONNX, demo forward, live | Không chạy; không có model được triển khai hoặc lệnh được gửi |

Không diễn giải việc qua test là có lợi thế thị trường. Sizing/risk vẫn độc lập
với dự đoán và toàn bộ test risk kế thừa nằm trong bộ 100 test.

## Nguồn phương pháp và hướng phát triển có điều kiện

[Bản đối chiếu nguồn web][4] ghi tám nguồn chính: scikit-learn về leakage,
chia chuỗi thời gian và scaling; ECB về tỷ giá tham chiếu; Guo et al. về
calibration; Grinsztajn et al. về benchmark tabular; PyTorch về reproducibility;
MQL5 về UTC và giới hạn lịch sử. Đây là tài liệu phương pháp/abstract đã đọc,
không phải bằng chứng lợi nhuận EURUSD. SSRN trả 403 nên không được nhận là
nguồn mới đã nghiên cứu. Không suy từ benchmark tabular rằng cây hoặc mạng
neural chắc chắn tốt hơn cho dữ liệu broker này.

Bước tiếp theo có thể thay đổi quyết định là có bid/ask tick và chi phí cash
broker đã xác minh, lịch phiên giao dịch và dữ liệu nguồn có vintage thật.
Sau đó cần đăng ký một giả thuyết mới trước chạy, bao gồm baseline phù hợp
(có thể là cây nếu được chọn), cách tạo cơ hội và đánh giá bất định. Chỉ khi
baseline đơn giản có bằng chứng ngoài mẫu tốt hơn và net expectancy bền vững
mới có cơ sở nghiên cứu sequence model/multi-encoder lớn. Candidate đã chốt
còn cần giai đoạn tương lai chưa xem, execution/ONNX parity và demo forward.
Không tiếp tục chỉnh ngưỡng trên các tháng vừa báo cáo để tìm kết quả dương.

## Tái lập và dấu vết

Môi trường đã chạy: Python 3.12.8, NumPy 2.5.5, virtualenv sẵn có. Các lệnh
chính dưới đây đã chạy tại thư mục dự án. Tên output đã tồn tại sẽ bị từ chối;
để chạy lại cần chọn tên mới, không xóa kết quả cũ.

```powershell
$env:PYTHONPATH='src'
& .venv/Scripts/python.exe -m unittest discover -s tests -v
& .venv/Scripts/python.exe -m ict_statistical_edge.opportunity_experiment --data-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/EURUSD_m5_episode_20261130.json
Invoke-WebRequest -Uri 'https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml' -OutFile 'E:/Project/ict_statistical_edge_ea/datasets/reference/ecb_20261130_system.xml' -UseBasicParsing
& .venv/Scripts/python.exe -m ict_statistical_edge.reference_data --output-dir datasets/reference/ECB_20261130_import --raw-file datasets/reference/ecb_20261130_system.xml
& .venv/Scripts/python.exe scripts/verify_episode_report.py --report reports/generated/EURUSD_m5_episode_20261130.json --reference-snapshot datasets/reference/ECB_20261130_import
```

Lần tải Python trực tiếp vào `ECB_20261130` bị chặn socket sandbox; lần
`ECB_20261130_network` báo CERTIFICATE_VERIFY_FAILED. Các thư mục thử không
bị xóa và không có manifest hợp lệ. Không dùng chúng làm bằng chứng dữ liệu.
Lệnh Windows ở trên chỉ chạy sau khi xác nhận tệp đích chưa tồn tại.

| Đối tượng cục bộ | SHA-256 |
| --- | --- |
| Kết quả JSON `reports/generated/EURUSD_m5_episode_20261130.json` | `d0c86e829c7b273cb8a4e9da091276abbaa4f8ccfbc1f5a52de123a19bc7711c` |
| Protocol [M5_EPISODE_PROTOCOL.md][1] | `178498a00bde00680c54587eeaee3b859f08679744fe93cb2b84fb0500ab528a` |
| Metadata broker gốc | `93ee9ab92d8a9bc50d1a5eea45fb0dfa3923946ac05da1f0d992809faf3b6db5` |
| Lịch cơ hội theo thứ tự | `c5340895af1378f67d14ba70c1a495f3e39f458a488d8c7edf9164e2f097771c` |
| XML ECB raw | `6a16cfb512ed1c09eb9a7cc7799e8261ff3423837bf5be2c4b4822386b980632` |
| CSV ECB normalized | `92ca92554e8f0cbce5b46e51c0753d4689ea6c6daab1c6af882f1a7b91fabcff` |
| Manifest ECB import | `79a2db8c2eb2ff2e0d6364f1d0b6110d8ad4e5fa85d293ed2f4b222470088c37` |
| Snapshot Git kế thừa `runtime/snapshots/inherited_20261130.bundle` | `255b38c98bbdc8c39cfb056557fce15e632e516405936dac90fa06a61cdffc84` |

JSON đầy đủ còn giữ hash từng module và từng CSV, thông số, source coverage,
thống kê loại mẫu, scaler/temperature, tất cả fold và reliability bins. Snapshot
Git chứa lịch sử đến `c04d4fe`, được tạo trước khi chỉnh sửa. Dữ liệu gốc,
snapshot, môi trường và output lớn tiếp tục nằm ngoài Git; các báo cáo cũ được
giữ nguyên. Phép đối soát không tự dựng lại độc lập mọi nhãn raw và không xác
thực broker/fill; giới hạn này được giữ rõ ràng.

[1]: ../docs/M5_EPISODE_PROTOCOL.md
[2]: https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml
[3]: https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html
[4]: ../research/literature/FOUNDATIONS.md#web-review--2026-11-30
