
import uuid
import enum

from sqlalchemy import (
    Integer,
    DateTime,
    Text,
    ForeignKey,
    UniqueConstraint,
    Index,
    func,
    Enum,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from datetime import datetime

from models.delivery_attempt import DeliveryAttemptModel
from db.session import Base


class DeliveryStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    SUCCESS = "success"
    FAILED = "failed"


class DeliveryModel(Base):
    __tablename__ = "deliveries"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("events.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    endpoint_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("endpoints.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    status: Mapped[DeliveryStatus] = mapped_column(
        Enum(
            DeliveryStatus,
            native_enum=False,
            values_callable=lambda enum_cls: [
                item.value for item in enum_cls
            ],
            create_constraint=True,
        ),
        default=DeliveryStatus.PENDING,
        nullable=False,
    )

    attempt_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )

    next_retry_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    processing_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_attempt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    last_response_status: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    last_error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    event = relationship(
        "EventModel",
        back_populates="deliveries",
    )

    endpoint = relationship(
        "EndpointModel",
        back_populates="deliveries",
    )

    attempts: Mapped[list["DeliveryAttemptModel"]] = relationship(
    "DeliveryAttemptModel",
    back_populates="delivery",
    order_by="DeliveryAttemptModel.attempt_number",
    )

    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "endpoint_id",
            name="uq_delivery_event_endpoint",
        ),
        Index(
            "ix_delivery_status_retry",
            "status",
            "next_retry_at",
        ),
    )
