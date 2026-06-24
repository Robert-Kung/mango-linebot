FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=Asia/Taipei

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 容器內固定監聽 8000；對外 port 由 docker-compose 映射（Cloudflare 端對映此 port）
EXPOSE 8000

CMD ["uvicorn", "main:build_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
