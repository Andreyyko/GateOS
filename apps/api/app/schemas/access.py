"""Access code schemas — PIN plaintext never stored; returned once on create only."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMModel


class AccessCodeCreate(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    pin: str = Field(min_length=4, max_length=12, pattern=r"^[0-9]+$")
    site_id: UUID | None = None
    gate_id: UUID | None = None
    expires_at: datetime | None = None
    max_uses: int | None = Field(default=None, ge=1, le=10000)
    one_time: bool = False
    issue_open_on_redeem: bool = Field(
        default=True,
        description="When redeemed successfully, issue OPEN for the target gate",
    )

    @field_validator("pin")
    @classmethod
    def pin_digits(cls, value: str) -> str:
        if not value.isdigit():
            raise ValueError("PIN must be numeric")
        return value


class AccessCodeOut(ORMModel):
    id: UUID
    organization_id: UUID
    site_id: UUID | None
    gate_id: UUID | None
    created_by_user_id: UUID | None
    label: str
    expires_at: datetime | None
    max_uses: int | None
    use_count: int
    one_time: bool
    is_revoked: bool
    revoked_at: datetime | None
    failed_attempts: int
    locked_until: datetime | None
    created_at: datetime
    updated_at: datetime


class AccessCodeCreated(BaseModel):
    code: AccessCodeOut
    pin: str = Field(description="Plaintext PIN — shown once; never stored")


class AccessAttemptOut(ORMModel):
    id: UUID
    access_code_id: UUID | None
    organization_id: UUID | None
    gate_id: UUID | None
    success: bool
    reason: str | None
    ip_address: str | None
    attempted_at: datetime
    created_at: datetime


class AccessRedeemRequest(BaseModel):
    pin: str = Field(min_length=4, max_length=12, pattern=r"^[0-9]+$")
    gate_id: UUID | None = None


class AccessRedeemResponse(BaseModel):
    success: bool
    reason: str
    access_code_id: UUID | None = None
    command_id: UUID | None = None
