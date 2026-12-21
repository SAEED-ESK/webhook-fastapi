from fastapi import APIRouter, Depends, Header, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from db.session import get_db
from models import EventModel, DeliveryModel, EndpointModel
from schemas.event import EventCreate, EventCreateResponse
from models.delivery import DeliveryStatus


router = APIRouter()


@router.post(
    "/",
    response_model=EventCreateResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_event(
    event_data: EventCreate,
    response: Response,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=1, max_length=255),
    db: Session = Depends(get_db),
):
    # 1. Check for an existing event
    existing_event = db.scalar(
        select(EventModel).where(
            EventModel.idempotency_key == idempotency_key
        )
    )

    if existing_event:
        response.status_code = status.HTTP_200_OK
        return EventCreateResponse(
            event_id=existing_event.id,
            deliveries_created=0,
        )

    try:
        # 2. Create a new event
        event = EventModel(
            event_type=event_data.event_type,
            payload=event_data.payload,
            idempotency_key=idempotency_key,
        )

        db.add(event)
        db.flush()

        # 3. Get active endpoints
        endpoints = db.scalars(
            select(EndpointModel).where(
                EndpointModel.is_active.is_(True)
            )
        ).all()

        # 4. Filter subscribed endpoints
        matching_endpoints = [
            endpoint
            for endpoint in endpoints
            if (
                not endpoint.subscribed_event_types
                or event_data.event_type
                in endpoint.subscribed_event_types
            )
        ]

        # 5. Create deliveries
        deliveries = [
            DeliveryModel(
                event_id=event.id,
                endpoint_id=endpoint.id,
                status=DeliveryStatus.PENDING,
            )
            for endpoint in matching_endpoints
        ]

        db.add_all(deliveries)

        # 6. Commit everything in one transaction
        db.commit()

        return EventCreateResponse(
            event_id=event.id,
            deliveries_created=len(deliveries),
        )

    except IntegrityError:
        db.rollback()

        # Check whether another concurrent request created the event
        existing_event = db.scalar(
            select(EventModel).where(
                EventModel.idempotency_key == idempotency_key
            )
        )

        if existing_event:
            response.status_code = status.HTTP_200_OK
            return EventCreateResponse(
                event_id=existing_event.id,
                deliveries_created=0,
            )

        raise

    except Exception:
        db.rollback()
        raise