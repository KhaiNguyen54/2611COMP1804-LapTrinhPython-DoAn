# Dự đoán và quản lý giá nhà Melbourne

Ứng dụng Streamlit dùng dữ liệu giao dịch nhà ở Melbourne để dự đoán giá bán theo AUD, phân tích thị trường và quản lý dữ liệu nhà trên MySQL. Ứng dụng cũng có luồng riêng để huấn luyện mô hình hồi quy trên dữ liệu người dùng tải lên, chẳng hạn giá nhà, giá xe hoặc giá sản phẩm.

- [Chạy bằng Docker](#chạy-bằng-docker)
- [Chạy trực tiếp bằng Python](#chạy-trực-tiếp-bằng-python)
- [Sử dụng ứng dụng](#sử-dụng-ứng-dụng)
- [Cấu trúc dự án](#cấu-trúc-dự-án)
- [Huấn luyện và kiểm thử](#huấn-luyện-và-kiểm-thử)

## Chạy bằng Docker

Cần Docker có hỗ trợ `docker compose`. Từ thư mục chứa `docker-compose.yml`, sao chép tệp mẫu.

```powershell
Copy-Item .env.example .env
```

Trên Linux hoặc macOS, dùng `cp .env.example .env`. Mở `.env` và điền các biến sau.

| Biến | Mục đích |
| --- | --- |
| `MYSQL_ROOT_PASSWORD` | Mật khẩu quản trị của MySQL. |
| `MYSQL_PASSWORD` | Mật khẩu tài khoản MySQL mà ứng dụng sử dụng. |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | Tài khoản quản trị của ứng dụng được tạo khi khởi tạo. Tên mặc định là `admin`. |
| `ALLOW_REGISTRATION` | Mặc định `0` cho demo public. Chỉ đặt `1` khi cần mở tự đăng ký. |
| `APP_PORT` | Cổng mở trên máy chủ, mặc định là `8501`. |

```bash
docker compose up -d --build
docker compose ps
```

Mở [http://localhost:8501](http://localhost:8501) hoặc cổng đã đặt trong `APP_PORT`. Compose khởi động MySQL 8.0 và ứng dụng Streamlit. Lần đầu, ứng dụng tạo bảng, nạp dữ liệu Melbourne và tạo tài khoản quản trị. Mô hình Melbourne được huấn luyện trong quá trình build image.

Ở màn giới thiệu **Melbourne Studio**, chọn **Vào công cụ định giá → Mẫu 3D** để mở thư viện chín mẫu kiến trúc. Chọn mẫu rồi bấm **Xem mô hình 3D** để xoay và thu phóng. Nút **Tham quan nhà 3D** mở chế độ xem nội thất. Các mẫu kiến trúc dùng để minh họa và độc lập với dữ liệu định giá.

Xem [nguồn Blender và quy trình cập nhật tài nguyên 3D](tools/architecture/README.md), cùng [ảnh chụp và kết quả kiểm tra tám mẫu](tools/architecture/review/gallery/README.md).

| Tác vụ | Lệnh hoặc cấu hình |
| --- | --- |
| Theo dõi quá trình khởi động | `docker compose logs -f app` |
| Dừng và giữ dữ liệu | `docker compose down` |
| Dựng lại sau khi sửa mã | `docker compose up -d --build` |
| Đổi mật khẩu quản trị | `docker compose exec app python manage_users.py passwd admin`. Dùng tên đã cấu hình nếu khác `admin`. |
| Đổi cổng khi 8501 đang được sử dụng | Đặt `APP_PORT=8502` trong `.env` rồi chạy `docker compose up -d`. |

Volume `db_data` lưu cơ sở dữ liệu. Volume `user_models` lưu các mô hình do người dùng lưu từ ứng dụng. Lệnh `docker compose down -v` xóa cả hai volume. Xem thêm cách sao lưu và xử lý lỗi khởi động trong [hướng dẫn triển khai](docs/05_TrienKhai.md).

## Chạy trực tiếp bằng Python

Dự án dùng Python 3.12 trong Docker và CI. Các lệnh dưới đây chạy từ thư mục gốc, dành cho PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
cd ml_pipeline
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Trên Linux hoặc macOS, kích hoạt môi trường bằng `source .venv/bin/activate`. Khi mở mục **Dự đoán** lần đầu, ứng dụng có thể huấn luyện mô hình Melbourne và lưu vào `ml_pipeline/models/best_pipeline.joblib`. Có thể tạo tệp này trước bằng `python train_model.py` trong `ml_pipeline/`.

### Kết nối MySQL cho bản chạy trực tiếp

Các mục **Dự đoán**, **Phân tích dữ liệu**, **Dữ liệu của bạn** với CSV hoặc dữ liệu mẫu, và **Về mô hình** có thể dùng khi chưa cấu hình MySQL. Muốn quản lý nhà, đăng nhập, lưu lịch sử và lưu mô hình theo tài khoản, hãy khởi động MySQL rồi chạy các lệnh sau trong `ml_pipeline/`.

```powershell
Copy-Item .env.example .env
```

Trên Linux hoặc macOS, dùng `cp .env.example .env`. Điền `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD` và `MYSQL_DATABASE` trong tệp vừa tạo. Tài khoản MySQL cần quyền tạo cơ sở dữ liệu và bảng, cùng quyền đọc và ghi dữ liệu của ứng dụng.

```bash
python init_db.py
python manage_users.py add admin --role admin
```

Lệnh tạo quản trị viên sẽ hỏi mật khẩu. Có thể dùng `ADMIN_USERNAME` và `ADMIN_PASSWORD` trong `ml_pipeline/.env` để `init_db.py` tạo tài khoản ngay khi khởi tạo. Chạy lại `init_db.py` sẽ bỏ qua bước nạp nếu bảng `houses` đã có dữ liệu. Tùy chọn `--no-seed` chỉ khởi tạo lược đồ và xử lý tài khoản quản trị nếu đã cấu hình. Tùy chọn `--reset` thay dữ liệu nhà và suburb bằng dữ liệu nguồn, đồng thời xóa lịch sử dự đoán. Xóa và nạp diễn ra trong một giao dịch và giữ các tài khoản hiện có.

| Tệp | Dùng khi nào |
| --- | --- |
| [`.env.example`](.env.example) → `.env` ở thư mục gốc | Mẫu biến cho Docker Compose. |
| [`ml_pipeline/.env.example`](ml_pipeline/.env.example) → `ml_pipeline/.env` | Mẫu biến cho Python và MySQL chạy trực tiếp. |

Git theo dõi hai tệp mẫu. Giữ các tệp `.env` chứa mật khẩu trên máy hoặc máy chủ triển khai.

## Sử dụng ứng dụng

[Xem ảnh giao diện trên máy tính và điện thoại](docs/studio/README.md)

Từ trang giới thiệu, chọn **Vào công cụ định giá** hoặc **Phân tích dữ liệu**. Mở thanh bên bằng nút ở góc trên bên trái để đăng nhập khi đã kết nối MySQL.

| Mục | Chức năng |
| --- | --- |
| **Dự đoán** | Chọn khu vực, loại nhà và thông tin căn nhà để xem giá dự đoán và khoảng ước lượng. Người dùng đăng nhập có thể lưu lượt dự đoán khi MySQL sẵn sàng. |
| **Phân tích dữ liệu** | Xem phân phối giá, xu hướng theo thời gian, so sánh vùng, loại nhà và khoảng cách đến trung tâm. |
| **Dữ liệu của bạn** | Tải CSV, dùng dữ liệu mẫu hoặc lấy dữ liệu trực tuyến sau khi đăng nhập. Huấn luyện, so sánh sai số và dự đoán một dòng hoặc cả tệp. |
| **Quản lý nhà** | Tìm kiếm, lọc và phân trang dữ liệu từ MySQL. Người dùng có thể thêm nhà và sửa hoặc xóa nhà do mình thêm. Quản trị viên có thể quản lý mọi bản ghi nhà. |
| **Lịch sử dự đoán** | Xem, cập nhật giá thực tế hoặc xóa lượt dự đoán của tài khoản. Quản trị viên có thể quản lý lịch sử của tất cả tài khoản. |
| **Về mô hình** | Xem kết quả đánh giá đã ghi nhận, sơ đồ pipeline và giới hạn của mô hình Melbourne. |
| **Tài khoản** | Mục dành cho quản trị viên để quản lý tài khoản. Đăng ký, đăng nhập và đổi mật khẩu nằm ở thanh bên. |

### Huấn luyện trên dữ liệu của bạn

1. Mở **Dữ liệu của bạn**, tải CSV có một cột giá và ít nhất một cột đặc trưng, hoặc chọn **Dùng dữ liệu mẫu**.
2. Chọn cột giá. Chọn cột ngày nếu muốn đánh giá theo thứ tự thời gian. Có thể bỏ các cột không dùng được khi dự đoán.
3. Bấm **Huấn luyện mô hình**. Ứng dụng làm sạch dữ liệu, chia train, validation và test, rồi so sánh Ridge, Random Forest và HistGradientBoosting với baseline dự đoán giá trung vị. Sau khi chọn mô hình theo MAE trên validation, ứng dụng báo cáo sai số trên test.
4. Dự đoán một dòng hoặc tải CSV chứa các cột đầu vào để dự đoán hàng loạt. CSV dự đoán không cần cột giá. Có thể tải xuống kết quả và lưu mô hình để dùng lại trong tài khoản.

Nguồn trực tuyến có thể là liên kết trực tiếp đến CSV hoặc JSON, hoặc tài nguyên trên cổng CKAN như [data.gov.au](https://data.gov.au/). Khi nguồn cung cấp thông tin giấy phép, ứng dụng hiển thị cùng dữ liệu.

## Cấu trúc dự án

| Đường dẫn | Nội dung |
| --- | --- |
| [`data/melb_data.csv`](data/melb_data.csv) | Dữ liệu nguồn gồm 13.580 giao dịch và 21 cột, dùng cho phân tích, huấn luyện và khởi tạo MySQL. |
| [`ml_pipeline/`](ml_pipeline/) | Mã ứng dụng, pipeline huấn luyện, dữ liệu đã chia, cấu hình và kiểm thử. |
| [`docs/`](docs/) | Tài liệu yêu cầu, kiến trúc, cơ sở dữ liệu, nguồn dữ liệu và triển khai. |
| [`report/`](report/) | Báo cáo LaTeX, hình minh họa, sơ đồ và ảnh giao diện. |
| [`tools/architecture/`](tools/architecture/) | Nguồn Blender, mã trình xem Three.js và kết quả kiểm tra mô hình. |
| [`Dockerfile`](Dockerfile), [`docker-compose.yml`](docker-compose.yml) | Định nghĩa image ứng dụng, dịch vụ Streamlit và MySQL, cổng và volume. |
| [`docker/entrypoint.sh`](docker/entrypoint.sh) | Chờ MySQL, khởi tạo dữ liệu và chạy Streamlit khi container khởi động. |
| [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | Chạy pytest với MySQL và kiểm tra ứng dụng khởi động bằng Docker Compose. |

### Các tệp chính trong `ml_pipeline/`

| Tệp hoặc thư mục | Vai trò |
| --- | --- |
| [`app.py`](ml_pipeline/app.py) | Điểm vào Streamlit, điều hướng và hiển thị chức năng dự đoán Melbourne. |
| [`predictor.py`](ml_pipeline/predictor.py), [`features.py`](ml_pipeline/features.py) | Nạp mô hình và bảng tra suburb, dựng đầu vào, làm sạch, tạo đặc trưng và tính giá dự đoán. |
| [`analysis.py`](ml_pipeline/analysis.py) | Tính thống kê và vẽ biểu đồ cho mục **Phân tích dữ liệu**. |
| [`automl.py`](ml_pipeline/automl.py), [`ui_custom.py`](ml_pipeline/ui_custom.py), [`online.py`](ml_pipeline/online.py) | Huấn luyện và dự đoán trên dữ liệu người dùng, giao diện tải dữ liệu và truy xuất CSV, JSON hoặc CKAN. |
| [`auth.py`](ml_pipeline/auth.py), [`ui_auth.py`](ml_pipeline/ui_auth.py), [`manage_users.py`](ml_pipeline/manage_users.py) | Xác thực, phân quyền, giao diện tài khoản và lệnh quản trị tài khoản. |
| [`db.py`](ml_pipeline/db.py), [`ui_manage.py`](ml_pipeline/ui_manage.py), [`validation.py`](ml_pipeline/validation.py) | Truy vấn MySQL, giao diện quản lý nhà và lịch sử, chuẩn hóa và kiểm tra dữ liệu nhà. |
| [`init_db.py`](ml_pipeline/init_db.py), [`sql/schema.sql`](ml_pipeline/sql/schema.sql) | Tạo bảng, nâng cấp lược đồ và nạp dữ liệu ban đầu. Lược đồ gồm `suburbs`, `houses`, `predictions` và `users`. |
| [`data/`](ml_pipeline/data/) | Các tệp `train.csv`, `val.csv` và `test.csv` đã chia theo thời gian cho mô hình Melbourne. |
| [`models/`](ml_pipeline/models/) | `best_params.json` chứa tham số huấn luyện. `app_metadata.json` chứa bảng tra suburb, giá trị mặc định và thông tin khoảng ước lượng. |
| `models/best_pipeline.joblib`, `models/user/` | Mô hình Melbourne sinh khi huấn luyện và các mô hình người dùng lưu theo tài khoản, tương ứng. Git bỏ qua các tệp này. |
| [`figures/`](ml_pipeline/figures/), [`Housing_Price_Analysis.ipynb`](ml_pipeline/Housing_Price_Analysis.ipynb) | Biểu đồ pipeline và notebook tổng hợp phân tích, huấn luyện, đánh giá. |
| [`requirements.txt`](ml_pipeline/requirements.txt), [`requirements-deploy.txt`](ml_pipeline/requirements-deploy.txt) | Phụ thuộc cho phát triển, phân tích và kiểm thử, cùng danh sách gọn hơn dùng trong Docker. |
| [`tests/`](ml_pipeline/tests/), [`pytest.ini`](ml_pipeline/pytest.ini) | Ca kiểm thử và cấu hình pytest. |

Báo cáo bắt đầu từ [`report/main.tex`](report/main.tex), nội dung nằm trong [`chapters/`](report/chapters/). [`make_figures.py`](report/make_figures.py) tạo hình minh họa và [`tinh_so_lieu.py`](report/tinh_so_lieu.py) tính số liệu sử dụng trong báo cáo.

## Huấn luyện và kiểm thử

### Pipeline dành cho bộ dữ liệu Melbourne

Chạy các bước sau trong `ml_pipeline/` sau khi cài `requirements.txt`.

| Thứ tự | Lệnh | Kết quả |
| --- | --- | --- |
| 1 | `python 01_eda.py` | Khảo sát dữ liệu, tạo `data_profile.json` và biểu đồ EDA. |
| 2 | `python 02_prep.py` | Làm sạch, tạo đặc trưng và xuất ba tập train, validation, test theo thời gian. |
| 3 | `python 03_model.py` | Huấn luyện, tinh chỉnh và so sánh mô hình trên validation. Xuất mô hình và `val_results.json`. |
| 4 | `python 04_error_analysis.py` | Phân tích sai số trên validation và tạo `error_analysis.json`. |
| 5 | `python build_app_assets.py` | Tạo bảng tra suburb, giá trị mặc định và khoảng ước lượng cho ứng dụng. |

[`05_final_test.py`](ml_pipeline/05_final_test.py) dùng để đánh giá cuối trên tập test sau khi đã chốt mô hình. Script tự dừng nếu `test_results.json` đã tồn tại. [`train_model.py`](ml_pipeline/train_model.py) là luồng riêng để tạo lại mô hình phục vụ ứng dụng từ tập train và tham số đã lưu. [`build_notebook.py`](ml_pipeline/build_notebook.py) tạo notebook tổng hợp.

Trên 1.754 giao dịch test từ tháng 8 đến tháng 9/2017, mô hình gốc đạt **MAE 182.198 AUD**, **MAPE 15,8%** và **R² 0,811**. Các số này lấy từ [kết quả test đã lưu](ml_pipeline/test_results.json). Mô hình phục vụ ứng dụng có thể được huấn luyện lại với phiên bản scikit-learn đang cài. Dữ liệu thuộc giai đoạn 2016–2017, vì vậy kết quả phù hợp để tham khảo và minh họa quy trình hồi quy.

### Kiểm thử

Chạy trong `ml_pipeline/`.

```bash
python -m pytest -q
```

CI chạy trên Python 3.12 và 3.13 với MySQL 8.0. Job kiểm tra Ruff, kiểu dữ liệu của `db.py` và yêu cầu độ phủ mã ứng dụng tối thiểu 80%. Đặt `REQUIRE_MYSQL_TESTS=1` khi cần pytest báo lỗi nếu MySQL kiểm thử không sẵn sàng.

Bộ kiểm thử bao gồm xử lý dữ liệu, AutoML, xác thực, truy cập MySQL và các luồng Streamlit qua AppTest. Kiểm thử tích hợp dùng cơ sở dữ liệu kiểm thử riêng. Các bài cần MySQL được bỏ qua nếu không thể kết nối.

## Tài liệu và giấy phép

- [Yêu cầu và tiêu chí nghiệm thu](docs/01_QuyTac_YeuCau.md)
- [Kiến trúc và phân quyền](docs/02_KienTruc.md)
- [Lược đồ và thao tác MySQL](docs/03_CoSoDuLieu.md)
- [Nguồn và mô tả dữ liệu](docs/04_NguonDuLieu.md)
- [Triển khai và vận hành](docs/05_TrienKhai.md)
- [Notebook phân tích và huấn luyện](ml_pipeline/Housing_Price_Analysis.ipynb)
- [Giấy phép MIT](LICENSE)
