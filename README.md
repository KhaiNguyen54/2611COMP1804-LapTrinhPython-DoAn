# Dự đoán giá nhà Melbourne

Cấu trúc: `data/melb_data.csv` (dữ liệu gốc) và `ml_pipeline/` (mã, mô hình, biểu đồ, notebook).

## Chạy giao diện
```
cd ml_pipeline
pip install -r requirements.txt
streamlit run app.py
```

## Chạy lại pipeline (theo thứ tự, trong thư mục ml_pipeline)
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
Gói không kèm file mô hình đã huấn luyện (`best_pipeline.joblib`) vì file này chỉ đọc được bằng đúng phiên bản scikit-learn đã tạo ra nó. Lần đầu chạy `streamlit run app.py`, app tự huấn luyện lại mô hình (khoảng vài chục giây) rồi lưu lại để các lần sau mở nhanh. Có thể chạy trước bằng `python train_model.py`. Nếu gặp lỗi khác về phiên bản: `pip install -U scikit-learn`.

Bộ quy tắc và tiêu chí nghiệm thu: [docs/01_QuyTac_YeuCau.md](docs/01_QuyTac_YeuCau.md).
