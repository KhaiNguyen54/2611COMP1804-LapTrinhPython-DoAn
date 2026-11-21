FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

WORKDIR /app
COPY ml_pipeline/requirements-deploy.txt ml_pipeline/requirements-deploy.txt
RUN pip install -r ml_pipeline/requirements-deploy.txt

COPY data data
COPY ml_pipeline ml_pipeline
COPY docker/entrypoint.sh /entrypoint.sh

# Chạy bằng tài khoản thường; thư mục mô hình người dùng ghi được (gắn volume lên đây)
# sed bỏ ký tự CR để script vẫn chạy được khi mã nguồn được clone trên Windows (xuống dòng CRLF)
RUN useradd --create-home app \
    && sed -i 's/\r$//' /entrypoint.sh \
    && chmod +x /entrypoint.sh \
    && mkdir -p ml_pipeline/models/user \
    && chown -R app:app /app
USER app
WORKDIR /app/ml_pipeline

# Huấn luyện sẵn mô hình trong image (chỉ dùng tập train) để khởi động nhanh và khớp phiên bản thư viện
RUN python train_model.py

EXPOSE 8501
HEALTHCHECK --interval=15s --timeout=5s --start-period=40s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=4).status == 200 else 1)"
ENTRYPOINT ["/entrypoint.sh"]
