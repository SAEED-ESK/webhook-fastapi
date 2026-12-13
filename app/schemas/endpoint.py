from datetime import datetime

from pydantic import BaseModel, ConfigDict, HttpUrl, Field


class EndpointCreate(BaseModel):
    url: HttpUrl
    subscribed_event_types: list[str]


class EndpointUpdate(BaseModel):
    url: HttpUrl | None = None
    subscribed_event_types: list[str] | None = None
    is_active: bool | None = None


class EndpointRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    url: HttpUrl
    is_active: bool
    subscribed_event_types: list[str]
    created_at: datetime

class EndpointCreated(EndpointRead):
    secret: str