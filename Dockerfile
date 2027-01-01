FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Thu muc du lieu (mount volume vao /data de khong mat shop.db)
RUN mkdir -p /data
ENV SHOP_DB=/data/shop.db

EXPOSE 8080
CMD ["sh", "-c", "gunicorn web:app --bind 0.0.0.0:${PORT:-8080} --workers 1 --threads 4 --timeout 60"]
