from pydantic import BaseModel, Field, field_validator
from typing import Optional


class CreateApiKeySchema(BaseModel):
    label: str = Field(..., min_length=1, max_length=60)
    expires_in_days: Optional[int] = Field(None, ge=1, le=365)

    @field_validator('label', mode='before')
    @classmethod
    def tidy_label(cls, label):
        return ' '.join(label.split()) if isinstance(label, str) else label
