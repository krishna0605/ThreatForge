"""Encrypts a real push message and reads it back the way a browser would.

The cryptography, pywebpush, py-vapid and http-ece releases have to agree with
each other, and a mismatch only shows up when a message is actually sent.
"""
import base64
import json
import os
from unittest.mock import patch

import http_ece
import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from app.services import notifications


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b'=').decode()


def test_push_message_is_signed_and_readable_by_the_browser(monkeypatch):
    browser_key = ec.generate_private_key(ec.SECP256R1())
    auth_secret = os.urandom(16)
    public_point = browser_key.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    server_key = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(
        notifications, '_vapid_private',
        lambda: _b64(server_key.private_numbers().private_value.to_bytes(32, 'big')),
    )
    monkeypatch.setattr(notifications, '_vapid_email', lambda: 'admin@example.com')

    created = requests.Response()
    created.status_code = 201
    with patch('requests.post', return_value=created) as post:
        sent = notifications._send_push(
            {
                'endpoint': 'https://push.example.com/subscription',
                'keys': {'p256dh': _b64(public_point), 'auth': _b64(auth_secret)},
            },
            'Scan finished', 'sample.exe needs review', '/scans/1',
        )

    assert sent is True
    call = post.call_args.kwargs
    assert 'authorization' in {name.lower() for name in call['headers']}
    message = json.loads(http_ece.decrypt(
        call['data'], private_key=browser_key, auth_secret=auth_secret, version='aes128gcm'
    ))
    assert message['title'] == 'Scan finished'
    assert message['url'] == '/scans/1'
