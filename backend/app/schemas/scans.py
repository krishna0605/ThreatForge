from typing import Optional

from pydantic import BaseModel, Field, field_validator


class ReviewSchema(BaseModel):
    reviewed: bool = True
    note: Optional[str] = Field(None, max_length=1000)

    @field_validator('note')
    @classmethod
    def drop_empty_note(cls, note):
        return (note or '').strip() or None
