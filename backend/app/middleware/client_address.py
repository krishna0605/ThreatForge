"""Finds the address of the visitor when the app runs behind a hosting provider's proxy."""
import ipaddress
import os


def address_header() -> str:
    """The header that the provider fills in itself, so a visitor cannot make one up."""
    chosen = os.getenv('CLIENT_ADDRESS_HEADER')
    if chosen is not None:
        return chosen
    if os.getenv('RENDER'):
        return 'CF-Connecting-IP'
    if os.getenv('RAILWAY_ENVIRONMENT_ID'):
        return 'X-Real-IP'
    return ''


class ClientAddress:
    """Without this, sign-in limits and session lists see the proxy instead of the visitor."""

    def __init__(self, app, header: str):
        self.app = app
        self.key = 'HTTP_' + header.upper().replace('-', '_')

    def __call__(self, environ, start_response):
        try:
            environ['REMOTE_ADDR'] = str(ipaddress.ip_address(environ.get(self.key, '').strip()))
        except ValueError:
            pass
        return self.app(environ, start_response)


def use_client_address(app):
    header = address_header()
    if header:
        app.wsgi_app = ClientAddress(app.wsgi_app, header)
