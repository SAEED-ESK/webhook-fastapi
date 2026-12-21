from uuid import UUID

from pydantic import BaseModel, Field, ConfigDict


class EventCreate(BaseModel):
    event_type: str = Field(min_length=1, max_length=100)
    payload: dict


class EventCreateResponse(BaseModel):
    event_id: UUID
    deliveries_created: int


class EventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_type: str
    payload: dict