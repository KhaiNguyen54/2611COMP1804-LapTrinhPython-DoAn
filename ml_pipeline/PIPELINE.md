# PIPELINE — Dự đoán giá nhà Melbourne (melb_data.csv)

| # | Bước | Trạng thái | Kết quả |
|---|------|-----------|---------|
| 1 | Data inspection | done | 13,580 dòng × 21 cột; 0 trùng lặp; thiếu: BuildingArea 47.5%, YearBuilt 39.6%, CouncilArea 10.1%, Car 0.5% |
| 2 | EDA | done | Giá lệch phải (skew ≈ 2.24) -> dùng log(Price); dữ liệu 01/2016–09/2017 |
| 3 | Define problem | approved-gate | Hợp đồng được duyệt 2026-09-29 |
| 4 | Data cleaning | done | 7 quy tắc (Landsize=0: 1,939 dòng; BuildingArea=0/>10k: 18; Bathroom=0: 34; YearBuilt<1800: 1; Landsize>100k: 1; CouncilArea thiếu -> 'Unknown': 1,369). Không xóa dòng nào |
| 5 | Data engineering | done | Thêm SaleMonth, HouseAge; bỏ Address, Bedroom2, Method, SellerG, Postcode; target = log(Price) |
| 6 | Split | done | Theo thời gian: train 9,587 (→03/06/2017), val 2,239 (17/06–29/07/2017), test 1,754 (12/08–23/09/2017) |
| 7 | Feature engineering | done | Cờ thiếu (add_indicator), log1p Landsize/BuildingArea, target-encoding Suburb & CouncilArea (fit trên train) |
| 8 | Preprocessing | done | ColumnTransformer trong features.py; 30 đặc trưng; 0 NaN ở train/val |
| 9 | Baseline | done | Dummy median: MAE 371,982 AUD; Ridge: MAE 189,514, MAPE 19.8%, R2 0.583 (validation) |
| 10 | Model training | done | HistGB mặc định MAE 143,426; RandomForest mặc định MAE 149,220 |
| 11 | Hyperparameter tuning | done | 20 cấu hình HistGB + 8 RF, chỉ dùng validation; HistGB tuned MAE 138,431 (MAPE 13.5%, R2 0.741); RF tuned MAE 146,303 |
| 12 | Model evaluation | done | Mô hình tốt nhất: HistGB (tuned), lưu ở models/best_pipeline.joblib (fit trên train). Test chưa được chạm |
| 13 | Error analysis | done | Trên validation: MAPE 12–14% ở h/t/u; Eastern Victoria 24% (31 dòng); 5% dòng tệ nhất gây 27.5% tổng sai số; căn Mulgrave 9 triệu (dự đoán 970k) là ngoại lai lớn nhất |
| 14 | Final test | done | Chạy đúng 1 lần: MAE 182,198 AUD, MAPE 15.8%, RMSE 282,203, R2 0.811 (dummy: MAE 466,224). Trong ±10%: 42.9%; trong ±20%: 72.3% |
| 15 | Deployment / interface | done | app.py (Streamlit) + models/best_pipeline.joblib + models/app_metadata.json; sơ đồ figures/architecture.png; đã kiểm thử tự động bằng AppTest |
| 16 | Monitoring plan | done | Xem mục Monitoring bên dưới |

- Gate A: approved 2026-09-29
- Gate B: approved 2026-09-29
- Gate C: approved 2026-09-29
- Gate D: approved 2026-09-29

## Figures
- Figure 01_missingness.png: BuildingArea và YearBuilt thiếu gần một nửa; cần chiến lược điền/đánh dấu thiếu, không được xóa dòng.
- Figure 02_target_distribution.png: giá lệch phải mạnh; log(giá) đối xứng hơn nên phù hợp làm mục tiêu huấn luyện.
- Figure 02_distributions.png: Landsize, BuildingArea có ngoại lai cực lớn; YearBuilt có giá trị vô lý (năm 1196).
- Figure 02_correlations.png: Rooms/Bedroom2/Bathroom tương quan dương với giá; YearBuilt và Distance tương quan âm.
- Figure 02_temporal_coverage.png: dữ liệu chỉ từ 28/01/2016 đến 23/09/2017; Q1/2016 gần như trống.
- Figure 02_price_by_category.png: giá khác biệt rõ theo loại nhà (h > t > u) và vùng.

## Prediction contract (đã duyệt ở cổng A, 2026-09-29)
- Target: Price (AUD), huấn luyện trên log(Price), báo cáo lại theo AUD.
- Đơn vị dự đoán: một căn nhà/đơn vị đã bán ở Melbourne.
- Thời điểm dự đoán: khi định giá, chỉ dùng thuộc tính căn nhà + vị trí + tháng/năm bán.
- Loại khỏi mô hình: Address (định danh), Bedroom2 (dư thừa Rooms), Method và SellerG (chỉ biết sau khi bán), Postcode (trùng thông tin với Suburb).
- Metric chính: MAE (AUD) + MAPE; phụ: RMSE, R². So với baseline dummy (trung vị) và Ridge.
- Split: theo thời gian (train ≈ đến 06/2017 trước, val, test = giai đoạn mới nhất).
- Ứng viên: Ridge, Random Forest, HistGradientBoosting. Không dùng mạng nơ-ron (dữ liệu dạng bảng, cỡ vừa).

- Figure 04_cleaning_rules.png: Landsize=0 (1,939 dòng) là quy tắc ảnh hưởng nhiều nhất; các ô thiếu được điền ở bước preprocessing, không xóa dòng.
- Figure 06_time_split.png: train < validation < test theo thời gian, không chồng lấn ngày nào.
- Figure 08_preprocessing_checks.png: giá trung vị val (816k) thấp hơn train (910k) do thời điểm bán khác nhau (dữ liệu quá ngắn để tách mùa vụ khỏi xu hướng); Suburb sau mã hóa có quan hệ rõ với log(giá).

Model rationale:
- traits: regression, 13,580 rows (medium), target skewed (log), has_datetime, no groups, high-cardinality categoricals (Suburb, CouncilArea)
- baseline: dummy median + Ridge regression on log(Price)
- candidates: HistGradientBoosting / LightGBM; random forest; Ridge with target-encoded suburb
- ruled out: neural nets (tabular, medium data); k-NN (mixed scales, weak on tabular); random split / k-fold (temporal data)
- metric: MAE (AUD) primary, MAPE + RMSE + R2 secondary

- Figure 12_model_comparison.png: mọi mô hình đều thắng baseline dummy; HistGB tuned có MAE thấp nhất (138k AUD), Ridge 189k.
- Figure 12_residuals.png: dự đoán bám sát đường chéo ở phân khúc thấp và trung bình, lệch nhiều hơn với nhà trên 1.5 triệu AUD.
- Figure 12_feature_importance.png: Distance, Type, Landsize, Rooms và vị trí (Lattitude/Longtitude) là các đặc trưng quan trọng nhất.

- Figure 13_error_by_segment.png: sai số tương đối khá đồng đều theo loại nhà và khoảng cách; vùng Eastern Victoria (31 dòng) sai nhiều nhất.
- Figure 14_test_results.png: trên test mô hình giảm MAE 61% so với dummy nhưng sai số cao hơn validation (182k so với 138k) và lệch sang dự đoán cao hơn giá thật.

- Figure architecture.png: sơ đồ 7 bước huấn luyện và 4 bước suy luận (nhập liệu → tự điền vị trí → mô hình → kết quả).

## Monitoring plan
- Theo dõi hằng tháng: MAPE và MAE khi có giá bán thật; giá trung vị mỗi tháng so với dữ liệu train (06/2017: 910k AUD).
- Cảnh báo (đề xuất): MAPE tháng > 20% (test hiện 15.8%) hoặc giá trung vị lệch > 15% so với train, hoặc > 5% giao dịch có suburb chưa từng thấy.
- Huấn luyện lại: mỗi quý hoặc khi vượt ngưỡng, chạy lại 02_prep.py → 03_model.py với dữ liệu mới, giữ chia theo thời gian.
- Rủi ro đã biết: mô hình chỉ thấy 2016–2017; sai số cao hơn với nhà < 600k và > 1.5M AUD; dải 80% lấy từ validation nên có thể hẹp hơn thực tế.

## Ghi chú sửa lỗi (2026-10-15)
- Lỗi `ModuleNotFoundError: No module named '_loss'` khi mở app: file models/best_pipeline.joblib được lưu bằng scikit-learn 1.8.0 và không đọc được trên phiên bản khác.
- Cách sửa: bỏ file .joblib khỏi gói; app.py tự gọi train_model.py (chỉ dùng tập train, tham số trong models/best_params.json) ở lần chạy đầu và lưu lại file mới, hợp với phiên bản scikit-learn trên máy.
- Lưu ý: tham số gốc của mô hình đã chọn không còn được lưu, nên tìm kiếm được chạy lại đúng quy trình (20 cấu hình, seed 0, chỉ dùng validation). Phiên bản scikit-learn khác cho ra cấu hình tốt nhất hơi khác (validation MAE 138,759 AUD, so với 138,431 trước đó). Số liệu test (MAE 182,198 AUD) là của mô hình gốc; mô hình huấn luyện lại không được chấm lại trên test để giữ nguyên tắc dùng test một lần. Sai số test được kỳ vọng ở mức tương đương.

## Trình huấn luyện cho dữ liệu bất kỳ (automl.py)
- Áp dụng cùng quy trình của pipeline này trong mã: chia trước khi học, chia theo thời gian khi có cột ngày, bộ tiền xử lý chỉ học từ train, baseline, chọn theo validation, test chấm một lần.
- Trên dữ liệu Melbourne (cùng cách chia 9,587/2,239/1,754 dòng) trình tự động cho test MAE khoảng 194,700 AUD, cao hơn bản thủ công (182,198 AUD) vì không dùng các biến thiết kế riêng cho bộ dữ liệu này. Đây là đánh đổi chấp nhận được của công cụ tổng quát.
