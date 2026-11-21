# Dự đoán và quản lý giá nhà Melbourne

Ứng dụng Streamlit thống nhất: dự đoán giá bằng Machine Learning (hồi quy), phân tích và trực quan hóa dữ liệu, quản lý dữ liệu nhà trên MySQL, và **huấn luyện rồi dự đoán trên bất kỳ tệp CSV giá nào do người dùng tải lên**.

- Dữ liệu: `data/melb_data.csv` (13,580 giao dịch, 21 thuộc tính). Mô tả: [docs/04_NguonDuLieu.md](docs/04_NguonDuLieu.md).
- Mã nguồn, mô hình, biểu đồ, notebook: `ml_pipeline/`.
- Kiến trúc: [docs/02_KienTruc.md](docs/02_KienTruc.md) · Cơ sở dữ liệu: [docs/03_CoSoDuLieu.md](docs/03_CoSoDuLieu.md) · Triển khai: [docs/05_TrienKhai.md](docs/05_TrienKhai.md) · Quy tắc và tiêu chí nghiệm thu: [docs/01_QuyTac_YeuCau.md](docs/01_QuyTac_YeuCau.md).

## Triển khai nhanh bằng Docker
```
cp .env.example .env        # điền MYSQL_ROOT_PASSWORD, MYSQL_PASSWORD và ADMIN_PASSWORD
docker compose up -d --build
```
Truy cập http://localhost:8501 (hoặc cổng đặt trong `APP_PORT` ở tệp `.env`). Ứng dụng và MySQL chạy cùng nhau, tự tạo CSDL, nạp dữ liệu và tạo tài khoản quản trị với tên `ADMIN_USERNAME` (mặc định `admin`) và mật khẩu `ADMIN_PASSWORD` khai báo trong `.env`. Lần đầu mất khoảng 1 đến 2 phút. Chi tiết: [docs/05_TrienKhai.md](docs/05_TrienKhai.md).

Sự cố thường gặp khi chạy Docker:
- Container `app` khởi động lại liên tục với thông báo `exec /entrypoint.sh: no such file or directory`: tệp `docker/entrypoint.sh` đang ở định dạng xuống dòng Windows (CRLF). Kho đã có `.gitattributes` và `Dockerfile` tự chuyển về LF; nếu vẫn gặp ở bản clone cũ, chạy `sed -i 's/\r$//' docker/entrypoint.sh` rồi `docker compose up -d --build`.
- Lỗi `ports are not available` khi mở cổng 8501: cổng đang bị chương trình khác dùng. Đặt `APP_PORT=8502` (hoặc cổng khác còn trống) trong `.env`, sau đó chạy lại `docker compose up -d`.

## Tài khoản
Đăng ký hoặc đăng nhập ở thanh bên (cần MySQL). Khách vẫn dự đoán, xem phân tích, tìm kiếm nhà và huấn luyện thử trên CSV của mình. Đăng nhập để lưu lịch sử dự đoán, thêm nhà (và sửa/xóa nhà do mình thêm), lưu mô hình; quản trị viên còn sửa/xóa mọi nhà và quản lý tài khoản. Phân quyền chi tiết: [docs/02_KienTruc.md](docs/02_KienTruc.md). Tạo quản trị viên đầu tiên khi chạy không Docker: `python manage_users.py add TEN --role admin`.

## Huấn luyện trên dữ liệu người dùng
Tab **Dữ liệu của bạn**: tải CSV có cột giá (hoặc bấm "Dùng dữ liệu mẫu"), chọn cột giá, bấm Huấn luyện. Sau khi đăng nhập còn có thể lấy dữ liệu từ Internet: dán đường dẫn trực tiếp tới CSV/JSON hoặc tìm bộ dữ liệu trên cổng dữ liệu mở CKAN (mặc định data.gov.au); ứng dụng hiển thị nguồn và giấy phép. Ứng dụng tự làm sạch, chia dữ liệu (theo thời gian nếu có cột ngày), huấn luyện baseline cùng 3 mô hình, báo sai số trên tập test rồi cho dự đoán một dòng hoặc cả tệp CSV.

## Chạy ứng dụng
```
cd ml_pipeline
pip install -r requirements.txt
streamlit run app.py
```
Lần đầu chạy, ứng dụng tự huấn luyện lại mô hình tại máy (vài chục giây) rồi lưu để các lần sau mở nhanh.

Các tab **Dự đoán**, **Phân tích dữ liệu**, **Dữ liệu của bạn**, **Về mô hình** dùng được ngay. Hai tab **Quản lý nhà** và **Lịch sử dự đoán**, cùng đăng nhập, cần MySQL:
```
copy .env.example .env      # (Windows)  hoặc: cp .env.example .env
# điền MYSQL_USER, MYSQL_PASSWORD... trong .env
python init_db.py           # tạo CSDL, bảng và nạp dữ liệu
python manage_users.py add TEN --role admin   # tạo quản trị viên đầu tiên (hỏi mật khẩu)
```

## Kiểm thử
```
cd ml_pipeline
python -m pytest -q
```
Kiểm thử CSDL chạy trên MySQL thật bằng CSDL tạm và tự xóa khi xong; không có MySQL thì các kiểm thử này được bỏ qua.

## Chạy lại pipeline Machine Learning (theo thứ tự, trong `ml_pipeline/`)
```
python 01_eda.py            # kiểm tra dữ liệu + EDA
python 02_prep.py           # làm sạch, chia theo thời gian, tiền xử lý
python 03_model.py          # baseline, huấn luyện, tinh chỉnh (validation)
python 04_error_analysis.py # phân tích lỗi (validation)
python build_app_assets.py  # bảng tra suburb + dải sai số cho app
```
`05_final_test.py` chỉ được chạy một lần và tự khóa nếu đã có `test_results.json` (xóa file này nếu muốn chạy lại toàn bộ từ đầu).

Notebook nộp bài: `ml_pipeline/Housing_Price_Analysis.ipynb`. Nhật ký các bước và quyết định: `ml_pipeline/PIPELINE.md`.

## Báo cáo (LaTeX)
Báo cáo đồ án (một bản chính thức, đầy đủ: dữ liệu, mô hình, mã nguồn, CSDL, giao diện, tính năng mở rộng, kiểm thử, triển khai) viết bằng LaTeX trong `report/`: mỗi chương một tệp ở `report/chapters/`, thông tin bìa (trường, khoa, họ tên, MSSV, nhóm, mã học phần, giảng viên) sửa ở đầu `report/main.tex`, logo ở `report/figures/logo-cntt.png`. Các hình phân tích sinh từ dữ liệu thật bằng chính các hàm của `ml_pipeline/analysis.py`.
```
cd report
python make_figures.py
xelatex main.tex
xelatex main.tex
```
Cần `xelatex` (hoặc chọn trình biên dịch XeLaTeX trên Overleaf); biên dịch ít nhất hai lần để mục lục và danh mục hình/bảng đúng. Chữ đỏ trong PDF là chỗ cần điền tay (ngày tải dữ liệu, ngày truy cập tài liệu). Ảnh chụp màn hình thật đặt vào `report/screenshots/` (tên tệp ghi trong khung giữ chỗ); tệp PDF không đưa lên repo.

## Lưu ý về phiên bản thư viện
Repo không kèm file mô hình đã huấn luyện (`best_pipeline.joblib`) vì file này chỉ đọc được bằng đúng phiên bản scikit-learn đã tạo ra nó. Có thể huấn luyện trước bằng `python train_model.py`.
