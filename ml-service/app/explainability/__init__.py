"""Research explainability utilities for ThreatForge experiment artifacts."""

__all__ = ["explain_run"]


def __getattr__(name):
    if name == "explain_run":
        from app.explainability.service import explain_run

        return explain_run
    raise AttributeError(name)
