"""Setup Prometheus metrics."""
from prometheus_client import Counter, Histogram, make_asgi_app
from fastapi import FastAPI

REQUEST_COUNT = Counter("masi_requests_total", "Total requests", ["method", "endpoint", "status"])
REQUEST_LATENCY = Histogram("masi_request_latency_seconds", "Request latency", ["endpoint"])
API_CALLS = Counter("masi_api_calls_total", "External API calls", ["provider"])
API_COST = Counter("masi_api_cost_dollars_total", "API cost in dollars", ["provider"])


def setup_metrics(app: FastAPI):
    metrics_app = make_asgi_app()
    app.mount("/metrics", metrics_app)
