"""Custom Prometheus metrics for ML inference and research API tracking."""
from prometheus_client import Histogram, Counter, Gauge

INFERENCE_LATENCY = Histogram(
    "ml_inference_duration_seconds",
    "Time spent on ML inference",
    labelnames=["model", "status"],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

INFERENCE_TOTAL = Counter(
    "ml_inference_total",
    "Total ML inference requests",
    labelnames=["model", "result"]
)

MODEL_LOAD_TOTAL = Counter(
    "ml_model_loads_total",
    "Total model load attempts",
    labelnames=["model", "status"]
)

MODEL_LOAD_STATUS = Gauge(
    "ml_model_load_status",
    "Current model load status, 1 for loaded and 0 for missing or failed",
    labelnames=["model"]
)

EXPLANATION_LATENCY = Histogram(
    "ml_explanation_duration_seconds",
    "Time spent generating ML explanations",
    labelnames=["mode", "model", "status"],
    buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0]
)

EXPLANATION_TOTAL = Counter(
    "ml_explanation_total",
    "Total explanation generation attempts",
    labelnames=["mode", "model", "status"]
)

RESEARCH_API_TOTAL = Counter(
    "ml_research_api_total",
    "Total ML research API requests",
    labelnames=["endpoint", "status"]
)
