import ipaddress
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class ChangePasswordSchema(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=72)


class SecondStepSchema(BaseModel):
    totp_code: str = Field(..., min_length=6, max_length=14)


class UpdatePreferencesSchema(BaseModel):
    session_timeout_enabled: Optional[bool] = None
    session_timeout_minutes: Optional[Literal[15, 30, 60, 240]] = None
    ip_whitelist_enabled: Optional[bool] = None
    google_second_step: Optional[bool] = None


class AddNetworkSchema(BaseModel):
    network: str = Field(..., max_length=50)
    label: Optional[str] = Field(None, max_length=60)

    @field_validator('network')
    @classmethod
    def read_network(cls, value):
        """Store 10.0.0.7/24 as 10.0.0.0/24, and one address as a network of its own."""
        try:
            network = ipaddress.ip_network(value.strip(), strict=False)
        except ValueError:
            raise ValueError('not an address or a network')
        return str(network)

    @field_validator('label')
    @classmethod
    def tidy_label(cls, value):
        return ' '.join(value.split()) or None if value else None
