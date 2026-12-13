"""Flask Application Factory"""
import os


from flask import Flask, jsonify, request
from flask_cors import CORS

from .config import Config
from .extensions import jwt, limiter, socketio

from opentelemetry import trace
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from prometheus_flask_exporter import PrometheusMetrics


# Configure Structlog
# Moved to logging_config.py


def create_app(config_class=Config):
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # 0. Configure Logging (Must be first to capture startup logs)
    from .logging_config import setup_logging
    setup_logging(app)

    # 1. Register Middleware (Early)
    from .middleware.client_address import use_client_address
    use_client_address(app)

    from .middleware.correlation import register_correlation_middleware
    register_correlation_middleware(app)

    from .middleware.request_timing import register_request_timing
    register_request_timing(app)

    # Security Headers (Talisman)
    from .middleware.security_headers import configure_security_headers
    configure_security_headers(app)

    # Initialize OpenTelemetry
    resource = Resource.create({"service.name": "backend"})
    trace.set_tracer_provider(TracerProvider(resource=resource))
    otel_endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    if otel_endpoint:
        tmp_provider = trace.get_tracer_provider()
        if tmp_provider:
            tmp_provider.add_span_processor(
                BatchSpanProcessor(OTLPSpanExporter(endpoint=otel_endpoint))
            )
    FlaskInstrumentor().instrument_app(app)

    # Initialize Prometheus Metrics
    metrics = PrometheusMetrics(app)
    metrics.info('app_info', 'Application info', version='1.0.0')

    # Initialize extensions
    jwt.init_app(app)
    limiter.init_app(app)
    # Strip whitespace from CORS origins and filter empty strings
    cors_origins = app.config.get('CORS_ORIGINS', '*')
    if isinstance(cors_origins, list):
        cors_origins = [o.strip() for o in cors_origins if o.strip()]
    CORS(app, origins=cors_origins, supports_credentials=True,
         allow_headers=['Content-Type', 'Authorization', 'X-Correlation-ID', 'X-Request-ID'],
         methods=['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'],
         max_age=7200)  # without it, browsers ask for permission before nearly every request
    socketio.init_app(app, cors_allowed_origins=cors_origins, async_mode='threading')

    # JWT blocklist check for revoked sessions
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        from .services.auth_service import is_token_revoked, token_session
        return is_token_revoked(token_session(jwt_payload))

    @jwt.token_verification_loader
    def verify_token_purpose(jwt_header, jwt_payload):
        """Prevent purpose-limited tokens from reaching ordinary API routes."""
        purpose = jwt_payload.get('purpose')
        if purpose is None:
            return True
        return (
            purpose == 'mfa_login'
            and request.method == 'POST'
            and request.path == '/api/auth/mfa/verify-login'
        )

    @jwt.token_verification_failed_loader
    def token_purpose_failed(jwt_header, jwt_payload):
        return jsonify({
            'status': 'error',
            'message': 'Token is not valid for this endpoint',
        }), 403

    # Register blueprints
    from .api import api_bp
    app.register_blueprint(api_bp, url_prefix='/api')

    from .api.shared import shared_bp
    app.register_blueprint(shared_bp, url_prefix='/api')

    from .api.security import security_bp
    app.register_blueprint(security_bp, url_prefix='/api')

    from .api.notifications_api import notifications_bp
    app.register_blueprint(notifications_bp, url_prefix='/api')

    # Register error handlers
    from .middleware.error_handler import register_error_handlers
    register_error_handlers(app)

    # Register CLI commands
    from .commands import seed_db_command, index_research_artifacts_command
    app.cli.add_command(seed_db_command)
    app.cli.add_command(index_research_artifacts_command)

    # Background scan worker: drains Redis jobs left by a previous deploy and
    # fails scans orphaned in queued/running. Off in tests; SCAN_WORKER_AUTOSTART=false disables it.
    if not app.config.get('TESTING') and os.getenv('SCAN_WORKER_AUTOSTART', 'true').lower() == 'true':
        from .services.scan_queue import start_worker
        start_worker(app)

    return app
