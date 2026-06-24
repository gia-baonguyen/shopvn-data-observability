FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir \
    fastapi==0.110.0 \
    uvicorn==0.27.1 \
    pymysql==1.1.0 \
    psycopg2-binary==2.9.9 \
    cryptography==41.0.7 \
    kafka-python==2.0.2

COPY app.py /app/

EXPOSE 8080

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
