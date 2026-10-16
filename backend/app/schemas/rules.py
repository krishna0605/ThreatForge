from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

MOST_CHARACTERS = 64_000
Severity = Literal['critical', 'high', 'medium', 'low']


class RuleTextSchema(BaseModel):
    rule_content: str = Field(..., min_length=1, max_length=MOST_CHARACTERS)


class CreateRuleSchema(RuleTextSchema):
    name: str = Field(..., min_length=1, max_length=100)
    category: str = Field('custom', pattern=r'^[a-z][a-z_-]{0,29}$')
    severity: Severity = 'medium'

    @field_validator('name', mode='before')
    @classmethod
    def tidy_name(cls, name):
        return ' '.join(name.split()) if isinstance(name, str) else name


class UpdateRuleSchema(CreateRuleSchema):
    """Only the fields that change have to be sent."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    rule_content: Optional[str] = Field(None, min_length=1, max_length=MOST_CHARACTERS)
    category: Optional[str] = Field(None, pattern=r'^[a-z][a-z_-]{0,29}$')
    severity: Optional[Severity] = None
    is_enabled: Optional[bool] = None
