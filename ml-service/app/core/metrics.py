"""Counts how often the research results are read and explained."""
from prometheus_client import Counter, Histogram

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
