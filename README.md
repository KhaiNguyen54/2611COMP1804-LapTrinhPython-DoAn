# Dự đoán và quản lý giá nhà Melbourne

Ứng dụng Streamlit thống nhất: dự đoán giá bằng Machine Learning (hồi quy), phân tích và trực quan hóa dữ liệu, quản lý dữ liệu nhà trên MySQL.

- Dữ liệu: `data/melb_data.csv` (13,580 giao dịch, 21 thuộc tính). Mô tả: [docs/04_NguonDuLieu.md](docs/04_NguonDuLieu.md).
- Mã nguồn, mô hình, biểu đồ, notebook: `ml_pipeline/`.
- Kiến trúc: [docs/02_KienTruc.md](docs/02_KienTruc.md) · Cơ sở dữ liệu: [docs/03_CoSoDuLieu.md](docs/03_CoSoDuLieu.md) · Quy tắc và tiêu chí nghiệm thu: [docs/01_QuyTac_YeuCau.md](docs/01_QuyTac_YeuCau.md).

## Chạy ứng dụng
```
cd ml_pipeline
pip install -r requirements.txt
streamlit run app.py
```
Lần đầu chạy, ứng dụng tự huấn luyện lại mô hình tại máy (vài chục giây) rồi lưu để các lần sau mở nhanh.

Các tab **Dự đoán**, **Phân tích dữ liệu**, **Về mô hình** dùng được ngay. Hai tab **Quản lý nhà** và **Lịch sử dự đoán** cần MySQL:
```
copy .env.example .env      # (Windows)  hoặc: cp .env.example .env
# điền MYSQL_USER, MYSQL_PASSWORD... trong .env
python init_db.py           # tạo CSDL, bảng và nạp dữ liệu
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

## Lưu ý về phiên bản thư viện
Repo không kèm file mô hình đã huấn luyện (`best_pipeline.joblib`) vì file này chỉ đọc được bằng đúng phiên bản scikit-learn đã tạo ra nó. Có thể huấn luyện trước bằng `python train_model.py`.
