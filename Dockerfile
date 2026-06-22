# ---- Stage 1: Build ----
FROM python:3.11-slim AS builder

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# ---- Stage 2: Production ----
FROM python:3.11-slim

WORKDIR /app

# Tạo user non-root TRƯỚC để copy gói vào home của nó (tránh /root/.local mà
# appuser không có quyền truy cập -> "uvicorn: Permission denied").
RUN useradd -m appuser

# Copy gói đã cài (pip --user) sang home appuser; PATH trỏ vào đó.
COPY --from=builder /root/.local /home/appuser/.local
ENV PATH=/home/appuser/.local/bin:$PATH

# Copy application code
COPY . .

# Tạo thư mục data + cấp quyền cho appuser (cả code lẫn gói trong home).
RUN mkdir -p /app/data && chown -R appuser:appuser /app /home/appuser/.local

USER appuser

# PORT do nền tảng (Render/Cloud Run...) inject; mặc định 8000 khi chạy local.
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://localhost:'+os.environ.get('PORT','8000')+'/health')" || exit 1

# Shell-form để ${PORT} được expand (exec-form không expand biến môi trường).
CMD uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-8000}
