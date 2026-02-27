"""Contact information schema."""

from typing import Literal

from pydantic import BaseModel, EmailStr, Field
from pydantic_extra_types.phone_numbers import PhoneNumber


class ContactInfo(BaseModel):
    """Contact information for legal intake."""

    full_name: str = Field(description="Full name of the client")
    email: EmailStr = Field(description="Email address")
    phone: PhoneNumber = Field(description="Phone number in E.164 format")
    preferred_contact: Literal["email", "phone", "sms"] = Field(
        default="email", description="Preferred contact method"
    )
    preferred_time: str | None = Field(
        default=None, description="Preferred contact time"
    )
