"""
============================================================
OpenTelemetry Init — Shared by all ShopVN services
============================================================
Single entry point: init_tracing(service_name).

Auto-instruments:
  - FastAPI (HTTP server spans)
  - httpx (outbound HTTP)
  - asyncpg / pymysql (DB calls — if installed)

Exports OTLP HTTP tới Jaeger collector (http://jaeger:4318/v1/traces).

Env vars:
  OTEL_EXPORTER_OTLP_ENDPOINT   default http://jaeger:4318
  OTEL_SERVICE_NAME             override service_name
  OTEL_ENABLED                  set "false" để disable (cho local dev)

Lưu ý: file này được COPY vào mỗi service Dockerfile (không share volume
vì docker build context bị isolate). Pattern: 1 file, duplicate vào mỗi
folder service.
============================================================
"""

import logging
import os

log = logging.getLogger("otel")

OTEL_ENABLED = os.getenv("OTEL_ENABLED", "true").lower() != "false"
OTEL_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://jaeger:4318")


def init_tracing(service_name: str, app=None):
    """Init OTel tracer + auto-instrument common libs.

    Args:
        service_name: shown in Jaeger UI (vd: "shopvn-gdpr-service")
        app: FastAPI instance (optional; instrument later via instrument_fastapi)

    Trả về tracer instance. Caller có thể dùng để tạo manual spans.
    """
    if not OTEL_ENABLED:
        log.info("OTEL disabled via env")
        return None

    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import SERVICE_NAME, Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
            OTLPSpanExporter,
        )

        service_name = os.getenv("OTEL_SERVICE_NAME", service_name)
        resource = Resource.create({
            SERVICE_NAME: service_name,
            "deployment.environment": os.getenv("DEPLOY_ENV", "dev"),
        })

        provider = TracerProvider(resource=resource)
        exporter = OTLPSpanExporter(
            endpoint=f"{OTEL_ENDPOINT}/v1/traces",
            timeout=5,
        )
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        # Auto-instrument httpx (outbound HTTP từ FastAPI services)
        try:
            from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
            HTTPXClientInstrumentor().instrument()
        except Exception as e:
            log.debug("httpx instrument skipped: %s", e)

        # Auto-instrument asyncpg (gdpr-service, compliance-ui)
        try:
            from opentelemetry.instrumentation.asyncpg import AsyncPGInstrumentor
            AsyncPGInstrumentor().instrument()
        except Exception as e:
            log.debug("asyncpg instrument skipped: %s", e)

        # Auto-instrument pymysql (gdpr-service)
        try:
            from opentelemetry.instrumentation.pymysql import PyMySQLInstrumentor
            PyMySQLInstrumentor().instrument()
        except Exception as e:
            log.debug("pymysql instrument skipped: %s", e)

        # FastAPI auto-instrument
        if app is not None:
            instrument_fastapi(app)

        log.info("OTEL initialized: service=%s endpoint=%s", service_name, OTEL_ENDPOINT)
        return trace.get_tracer(service_name)

    except ImportError as e:
        log.warning("OTEL packages not installed, skipping: %s", e)
        return None


def instrument_fastapi(app):
    """Attach FastAPI auto-instrumentation tới app sau khi init_tracing()."""
    if not OTEL_ENABLED:
        return
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        # Only exclude /health to avoid noisy healthcheck spans.
        # NOTE: do NOT exclude "/" alone — it matches everything via regex prefix.
        FastAPIInstrumentor.instrument_app(app, excluded_urls="/health$")
        log.info("FastAPI instrumented")
    except Exception as e:
        log.warning("FastAPI instrument failed: %s", e)
