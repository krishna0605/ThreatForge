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


class PushSubscriptionSchema(BaseModel):
    # Subscription object structure depends on browser but usually contains endpoint and keys
    subscription: Dict[str, Any] = Field(..., description="Push subscription object")


class TestNotificationSchema(BaseModel):
    channel: Optional[str] = Field('all', pattern='^(all|email|push)$')
