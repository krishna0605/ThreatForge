from typing import Optional
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, field_validator

# The services browsers receive their messages through. The server sends requests to these
# addresses, so any other one could be used to reach things inside its own network.
PUSH_SERVICES = ('fcm.googleapis.com', 'push.services.mozilla.com', 'notify.windows.com', 'push.apple.com')


class UpdateNotificationPrefsSchema(BaseModel):
    email_threat_alerts: Optional[bool] = None
    email_scan_completions: Optional[bool] = None
    push_critical_alerts: Optional[bool] = None
    push_scan_updates: Optional[bool] = None


class PushKeys(BaseModel):
    p256dh: str = Field(..., max_length=200)
    auth: str = Field(..., max_length=100)


class PushSubscription(BaseModel):
    endpoint: str = Field(..., max_length=1000)
    keys: PushKeys

    @field_validator('endpoint')
    @classmethod
    def known_service(cls, address):
        parts = urlsplit(address)
        host = parts.hostname or ''
        if parts.scheme != 'https' or not any(host == name or host.endswith(f'.{name}') for name in PUSH_SERVICES):
            raise ValueError('not a known push service')
        return address


class PushSubscriptionSchema(BaseModel):
    subscription: PushSubscription
