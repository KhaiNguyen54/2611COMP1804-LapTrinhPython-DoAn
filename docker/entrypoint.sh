#!/bin/sh
# Khởi động ứng dụng: chờ MySQL, tạo bảng và nạp dữ liệu (chạy lặp lại an toàn), bảo đảm có mô hình, rồi chạy Streamlit.
set -e
APP_DIR="${APP_DIR:-/app/ml_pipeline}"
PORT="${APP_PORT_INTERNAL:-8501}"
cd "$APP_DIR"

echo "Chờ MySQL tại ${MYSQL_HOST:-127.0.0.1}:${MYSQL_PORT:-3306}..."
python - <<'PY'
import sys, time
import db
for _ in range(60):
    try:
        with db.connect(use_database=False):
            sys.exit(0)
    except Exception as e:  # noqa: BLE001
        last = e
        time.sleep(2)
sys.exit(f"MySQL chưa sẵn sàng sau 2 phút: {last}")
PY

python init_db.py
[ -f models/best_pipeline.joblib ] || python train_model.py

exec streamlit run app.py --server.address=0.0.0.0 --server.port="$PORT" --server.headless=true
