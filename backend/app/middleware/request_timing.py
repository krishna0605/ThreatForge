"""Lightweight request timing logs for API latency diagnostics."""
import logging
import time

from flask import request

logger = logging.getLogger('threatforge.timing')


def register_request_timing(app):
    """Log slow requests and add a duration header for browser/network inspection."""

    @app.before_request
    def start_timer():
        request._threatforge_start_time = time.perf_counter()

    @app.after_request
    def log_duration(response):
        started = getattr(request, '_threatforge_start_time', None)
        if started is None:
            return response

        duration_ms = (time.perf_counter() - started) * 1000
        response.headers['X-Response-Time-Ms'] = f'{duration_ms:.1f}'

        threshold = app.config.get('SLOW_REQUEST_MS', 500)
        if duration_ms >= threshold:
            logger.warning(
                "slow_request method=%s path=%s status=%s duration_ms=%.1f",
                request.method,
                request.path,
                response.status_code,
                duration_ms,
            )
        else:
            logger.info(
                "request_timing method=%s path=%s status=%s duration_ms=%.1f",
                request.method,
                request.path,
                response.status_code,
                duration_ms,
            )

        return response
