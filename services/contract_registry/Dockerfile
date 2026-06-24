FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir \
    fastapi==0.110.0 \
    uvicorn==0.27.1 \
    jinja2==3.1.3 \
    pyyaml==6.0.1 \
    jsonschema==4.21.1 \
    opentelemetry-api==1.24.0 \
    opentelemetry-sdk==1.24.0 \
    opentelemetry-exporter-otlp-proto-http==1.24.0 \
    opentelemetry-instrumentation-fastapi==0.45b0 \
    opentelemetry-instrumentation-httpx==0.45b0

# Code mount qua volume nên không cần COPY
EXPOSE 8080

CMD ["uvicorn", "services.contract_registry.app:app", "--host", "0.0.0.0", "--port", "8080"]
