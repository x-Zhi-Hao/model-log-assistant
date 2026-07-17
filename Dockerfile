FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

#下载文件
COPY app ./app

#声明端口 8000
EXPOSE 8000

#
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
