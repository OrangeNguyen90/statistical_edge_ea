# Kết quả triển khai yêu cầu master — 2026-11-30

Đã hoàn thành đợt audit và bổ sung nền dữ liệu/đặc trưng có kiểm thử. **Chưa
hoàn thành toàn bộ EA trong tài liệu yêu cầu**, chưa xác nhận hàng hóa tốt nhất
để giao dịch, chưa có mô hình ML/DL mới đủ điều kiện triển khai. Quyết định giữ
**NO VALIDATED EDGE / NO TRADE**, chế độ **SIGNAL ONLY**.

## Công việc thực hiện và tài liệu bàn giao

| Thành phần | Kết quả có thật |
| --- | --- |
| Audit A–I | [Ma trận hiện trạng](MASTER_AUDIT_20261130.md) đối chiếu toàn bộ yêu cầu, thuật toán, dữ liệu, ML/backtest/risk/MQL5 và các phần chưa đủ điều kiện |
| Giao thức | [MASTER-DATA-001](../docs/MASTER_UPGRADE_PROTOCOL.md), commit `8f92a29` trước triển khai và chạy nguồn |
| Nguồn | [Data Source Registry](../docs/DATA_SOURCE_REGISTRY.md), gồm broker, ECB, CFTC, dự án liên quan và các nguồn còn thiếu |
| Công thức | [ICT Mathematical Specification](../docs/ICT_MATHEMATICAL_SPEC.md) phân biệt thuật toán đã có và đề xuất chưa triển khai; không gán nhãn ICT phổ quát cho định nghĩa riêng |
| ML/DL | [Hypothesis Registry và kế hoạch tích hợp](../docs/HYPOTHESIS_REGISTRY.md): baseline→tree→MLP→fusion có điều kiện; schema, chronology, calibration, ablation và ensemble chống leakage |
| CFTC | [cot_data.py](../src/ict_statistical_edge/cot_data.py): ba họ báo cáo, hai scope, kiểm tra schema/số liệu, snapshot raw/normalized/manifest và đối soát lại từ raw |
| Point-in-time | [point_in_time.py](../src/ict_statistical_edge/point_in_time.py): immutable observations, latest-known revision theo từng ngày, chặn timestamp mơ hồ, staleness và exact feature schema |
| Context | [market_context.py](../src/ict_statistical_edge/market_context.py): IPDA 20/40/60/80 observed bars, ADR5, synchronized ROC ranking, thống kê mùa vụ tháng và session anchor/DST |
| Lệnh kiểm tra | [source_qualification.py](../src/ict_statistical_edge/source_qualification.py): xác minh nguồn CFTC/broker, kiểm thời điểm khả dụng, bốn cửa sổ COT, ghi hashes và lý do NO TRADE |
| Kiểm thử | Bốn tệp test mới, 28 test mới; toàn bộ 128 unittest qua |

Giữ layout package src và dependencies cũ. Không thêm module rỗng,
PostgreSQL migration, framework DL hoặc dịch vụ inference khi chưa có dữ liệu
đủ điều kiện. Snapshot CFTC và output lớn nằm ngoài Git; raw liên quan và
broker exports không bị sửa. Tệp yêu cầu đính kèm chỉ đọc.

## Dữ liệu thật đã nhập và kiểm chứng

Nguồn: tệp CFTC-format `FinFutYY.txt` đã có trong dự án `global_futures_oi`.
Đây là **local import**, không phải lần tải mới từ CFTC và không tự xác thực
nguồn gốc độc lập. Header/row khai báo **TFF futures-only**; không gọi 107 mã
thị trường tài chính trong tệp là 107 hàng hóa.

| Chỉ tiêu | Kết quả |
| --- | ---: |
| Dòng báo cáo nguồn | 3.625 |
| Mã thị trường | 107 |
| Nhóm/mã | 5: dealer, asset manager, leveraged funds, other reportable, nonreportable |
| Bản ghi nhóm vị thế | 18.125 |
| Chuỗi định danh riêng | 535 |
| Ngày quan sát | 06/01/2026–13/10/2026 |
| Mốc receipt/availability UTC | 2026-11-30T08:16:16.000441+00:00 |
| Publication timestamp | Không biết; giữ null |
| Cửa sổ kiểm tra | 13, 26, 52, 156 báo cáo quan sát |
| Tổ hợp chuỗi/cửa sổ | 2.140 |
| Kết quả tại receipt với max_age 14 ngày | 2.140 UNAVAILABLE: `stale_observation` |
| Kiểm tra trước receipt một microsecond | Tất cả 535 chuỗi không khả dụng |

Ngày dữ liệu mới nhất cách receipt khoảng 48 ngày. Nhập lại dữ liệu cũ không
biến nó thành dữ liệu mới. Không nới giới hạn 14 ngày để ép xuất tín hiệu.
52/156 kỳ còn có thể thiếu lịch sử; lỗi độ cũ chặn trước nên không suy rằng
mọi chuỗi đã đủ các độ dài này. Không có COT features nào vào train lịch sử.

Đối soát lại năm tệp broker gốc: **134.431 dòng**, hashes khớp metadata cũ.
D1 có **391 nến**, 65 khoảng dài hơn 24 giờ; con số gap bao gồm khả năng nghỉ
phiên/cuối tuần, không tự kết luận 65 lỗi dữ liệu. Không đủ 5 năm mùa vụ hoặc
nhiều hàng hóa. Chỉ quét coverage; không chạy nghiên cứu IPDA/seasonality/
relative strength trên lịch sử broker trong đợt này.

## Thuật toán và giới hạn

COT tính net, net change, net/OI, rolling index, midrank percentile, z-score,
OI change/ratio/z-score. Nhóm báo cáo và scope không trộn. Khi phương sai hoặc
range bằng 0, đặc trưng liên quan là undefined, không thay bằng 0. Đầu vào
ML/DL yêu cầu vector đầy đủ và đúng schema; packet COT từ chối kết quả PARTIAL.
Các cửa sổ đếm số báo cáo thực thấy và giữ số khoảng không phải bảy ngày.

Context giá chỉ dùng nến đã đóng. IPDA ở đây là range proxy, không phải thuật
toán nội bộ ngân hàng. ADR5 khác độ lệch chuẩn. Ranking yêu cầu toàn bộ lưới
timestamp trùng nhau; nó không phải xếp hạng lợi nhuận kỳ vọng. Seasonality
đòi đúng các năm trước, thiếu năm thì unavailable; giữ toàn bộ ngoại lệ.
Khoảng bootstrap năm chỉ mô tả, chưa điều chỉnh phụ thuộc/multiple testing.
Không có corpus mùa vụ thật để chạy trong đợt này. MN1 tự suy từ D1 thiếu phiên,
rollover/back-adjustment và giá futures âm chưa được hỗ trợ.

Các phép tính mới không được tự đưa vào evaluator cũ: provenance cũ chỉ nhận
M5/HTF. Joint macro/intraday training cần protocol và evaluator tương ứng.
Hai-hidden-layer MLP NumPy và logistic kế thừa vẫn được giữ, cùng các kết quả
âm. Chưa có cơ sở chuyển sang LSTM/GRU/TCN/Transformer/TFT/multi-branch hoặc
ensemble đã fit. Đây là quyết định dựa trên cổng bằng chứng của dự án và chính
tài liệu yêu cầu, không phải kết luận rằng DL không thể hữu ích.

## Kiểm thử và bằng chứng thực thi

| Hoạt động | Thực tế |
| --- | --- |
| Baseline trước sửa | 100 test qua, 10,473 giây; wrapper PowerShell Tee/stderr trả 1 dù unittest OK, được ghi rõ trong audit |
| Focused tests ban đầu | Point-in-time 8, COT 8, context 9: tất cả qua; sau đó thêm 3 kiểm tra packet/manifest/output collision |
| Full suite cuối | **128 tests, 7,978 giây, OK, process exit 0** |
| Editor diagnostics | Không lỗi trên bốn production modules và bốn test files mới |
| As-of/leakage | Exact receipt/close boundaries; revision đến muộn không đổi quyết định trước; future suffix; missing/duplicate/stale/schema/NaN bị chặn |
| Đồng bộ/DST | Khác lưới ngày bị từ chối; mùa vụ thiếu năm bị từ chối; NY midnight EDT/EST đúng; local time trùng/không tồn tại bị từ chối |
| Snapshot | Không ghi đè; import lỗi giữ raw không publish manifest; raw hash/normalized content/coverage giả bị từ chối, kể cả khi normalized hash được tính lại |
| Dữ liệu thật | Import CFTC + hai lần source qualification; lần v2 làm rõ reason stale, không thay kết quả nghiên cứu |
| Saved evidence cũ | Chạy lại verifier M5-EPISODE-001: hashes/counts/pooled arithmetic/ECB as-of vẫn khớp |
| Kiểm report mới | Inline assertions khớp code/protocol hashes, 2.140 kết quả stale và 134.431 broker rows |
| Training fixture | Các unittest ML/MLP kế thừa có fit dữ liệu nhân tạo; chỉ xác minh phần mềm |
| Training thị trường mới | **Không chạy** logistic/MLP/PyTorch/tree/fusion mới |
| Broker backtest mới | **Không chạy** Strategy Tester, real-tick hoặc OHLC performance trial mới |
| MQL5/ONNX/parity | **Không compile mới**, không export ONNX, không golden comparison |
| Demo/live | **Không forward test**, không kết nối/vận hành tài khoản, không gửi lệnh |

## Tái lập

Python 3.12.8, virtualenv sẵn có. Không cài thêm dependency. Các lệnh chính
thực sự đã chạy tại root của dự án:

```powershell
git bundle create runtime/snapshots/inherited_master_20261130.bundle --all
git bundle verify runtime/snapshots/inherited_master_20261130.bundle
$env:PYTHONPATH='src'
& .venv/Scripts/python.exe -m unittest discover -s tests -p test_point_in_time.py -v
& .venv/Scripts/python.exe -m unittest discover -s tests -p test_cot_data.py -v
& .venv/Scripts/python.exe -m unittest discover -s tests -p test_market_context.py -v
& .venv/Scripts/python.exe -m unittest discover -s tests -v
& .venv/Scripts/python.exe -m ict_statistical_edge.cot_data --source E:/Project/global_futures_oi/data/cfc/raw/FinFutYY.txt --output-dir datasets/reference/CFTC_TFF_master_20261130 --family tff --scope futures_only
& .venv/Scripts/python.exe -m ict_statistical_edge.source_qualification --snapshot datasets/reference/CFTC_TFF_master_20261130 --broker-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/master_source_qualification_20261130.json
& .venv/Scripts/python.exe -m ict_statistical_edge.source_qualification --snapshot datasets/reference/CFTC_TFF_master_20261130 --broker-dir datasets/Exness-MT5Trial6/EURUSD --output reports/generated/master_source_qualification_20261130_v2.json
& .venv/Scripts/python.exe scripts/verify_episode_report.py --report reports/generated/EURUSD_m5_episode_20261130.json --reference-snapshot datasets/reference/ECB_20261130_import
git diff --check
```

Để chạy lại import/report phải chọn **đường dẫn mới**. Snapshot mới có receipt
mới và hash normalized khác theo thiết kế. Việc qualification v2 chỉ bổ sung
reason code chính xác sau lần đầu; bản đầu vẫn giữ nguyên. Lệnh đối soát inline
đã chạy:

```powershell
& .venv/Scripts/python.exe -c "import json; from pathlib import Path; from ict_statistical_edge.data import sha256_file; p=Path('reports/generated/master_source_qualification_20261130_v2.json'); r=json.loads(p.read_text()); assert all(sha256_file(Path('src/ict_statistical_edge')/name)==value for name,value in r['code_sha256'].items()); assert sha256_file('docs/MASTER_UPGRADE_PROTOCOL.md')==r['protocol_sha256']; assert sum(r['feature_status_counts'].values())==r['series']*4==2140; assert all(x['reason']=='stale_observation' for x in r['feature_qualification']); assert sum(x['quality']['rows'] for x in r['broker_sources'].values())==134431; print('PASS: code/protocol hashes, 2140 stale checks, 134431 original broker rows')"
```

## Hashes và bảo toàn nguồn

| Đối tượng | SHA-256 |
| --- | --- |
| Attachment yêu cầu chỉ đọc | `40fd316782d015be213c0c551d020deec85e347de032d23f29f8782570eff838` |
| Snapshot Git trước sửa | `c66b864a70918f503464f3216a3636cfc0ba72fe64c6a75bb179ab6073c775e6` |
| Protocol MASTER-DATA-001 | `d6a427f22124be8e3cfe0acdc79e3244b8b0faf70788f39b5b044f1750e50998` |
| CFTC raw | `f4daeefaac5140d11f4cb39367f09fc17fbc997d0e8538763abd3b8423b2361c` |
| CFTC normalized | `a634fb4ec0a5bb1aaed5938a8b05558ba455ae157571dba2466f9b4c24084836` |
| CFTC manifest | `b9a21a673010e8d8285c6a013066d4321ae46e6fa0599a93b99ca25987c0fd7d` |
| Qualification đầu | `b5a03829ce10d8129df9079900c008c8ef2d5592b8993760f8e05fdb0521bc16` |
| Qualification v2 cuối | `c64ade8b22a344bf5a6424d8860e018d454ade7a89f0686c2a4b60d13eb69511` |

## Các cổng còn mở và bước tiếp theo

1. Nguồn hàng hóa nhiều năm theo hợp đồng, roll/calendar/mapping đã xác minh;
   historical vintages hoặc thu thập prospective thật. TFF cũ không đủ.
2. Bid/ask ticks, commission/slippage cash và market sessions của broker;
   không giảm yêu cầu này bằng các số giả định đẹp hơn.
3. Đăng ký một trial ablation cụ thể trước chạy: cùng opportunity set,
   frequency/logistic/tree baseline, planned-horizon purge/calibration và
   multiple-testing family; kiểm định ngoài mẫu trước neural/fusion mới.
4. Những phần ICT chưa có mã trong bảng audit cần implementation và kiểm thử
   causal trước nghiên cứu. Chưa có complete PD matrix, news archive, SMT,
   structural entry state machine hoặc xác suất nhiều mục tiêu R.
5. Chỉ sau bằng chứng đủ mạnh mới tới MT5 dashboard inference, ONNX/parity,
   cross-market portfolio stress, demo forward; giao dịch tiền thật vẫn tắt.

Không bảo đảm lợi nhuận/bảo toàn vốn. Kết quả đúng của đợt này là phần mềm có
thêm chức năng đã kiểm thử và nguồn bị từ chối minh bạch khi không đủ điều kiện.
