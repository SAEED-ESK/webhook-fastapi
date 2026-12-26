from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from models.delivery import DeliveryStatus


class DeliveryAttemptRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    attempt_number: int
    response_status: int | None
    response_body: str | None
    error: str | None
    duration_ms: int
    attempted_at: datetime


class DeliveryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_id: UUID
    endpoint_id: int
    status: DeliveryStatus
    attempt_count: int
    next_retry_at: datetime
    last_attempt_at: datetime | None
    last_response_status: int | None
    last_error: str | None
    created_at: datetime


class DeliveryDetail(DeliveryRead):
    attempts: list[DeliveryAttemptRead]