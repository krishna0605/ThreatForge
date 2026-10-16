from flask import current_app, has_request_context, request


def frontend_url() -> str:
    """Where people open the app. A request itself comes through the app's own server."""
    allowed = [origin.strip() for origin in current_app.config.get('CORS_ORIGINS') or []]
    address = (
        current_app.config.get('FRONTEND_URL')
        or next((origin for origin in allowed if origin and origin != '*'), None)
        or (request.headers.get('Origin') if has_request_context() else None)
        or 'http://localhost:3000'
    )
    return address.rstrip('/')
