from uuid import UUID
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from db.session import get_db
from models.delivery import DeliveryModel, DeliveryStatus
from schemas.delivery import DeliveryRead, DeliveryDetail


router = APIRouter()


def get_delivery_or_404(
    delivery_id: UUID,
    db: Session = Depends(get_db),
):
    delivery = db.get(DeliveryModel, delivery_id)

    if delivery is None:
        raise HTTPException(
            status_code=404,
            detail="Delivery not found",
        )

    return delivery

@router.get("/", response_model=list[DeliveryRead])
def list_deliveries(
    status: DeliveryStatus | None = None,
    endpoint_id: int | None = None,
    event_id: UUID | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(DeliveryModel)

    if status is not None:
        query = query.where(DeliveryModel.status == status)

    if endpoint_id is not None:
        query = query.where(
            DeliveryModel.endpoint_id == endpoint_id
        )

    if event_id is not None:
        query = query.where(
            DeliveryModel.event_id == event_id
        )

    query = (
        query
        .order_by(
            DeliveryModel.created_at.desc(),
            DeliveryModel.id
        )
        .offset(skip)
        .limit(limit)
    )

    deliveries = db.scalars(query).all()

    return deliveries

@router.get(
    "/{delivery_id}",
    response_model=DeliveryDetail,
)
def get_delivery(
    delivery_id: UUID,
    db: Session = Depends(get_db),
):
    delivery = db.scalar(
        select(DeliveryModel)
        .options(
            selectinload(DeliveryModel.attempts)
        )
        .where(DeliveryModel.id == delivery_id)
    )

    if delivery is None:
        raise HTTPException(
            status_code=404,
            detail="Delivery not found",
        )

    return delivery

@router.post(
    "/{delivery_id}/replay",
    response_model=DeliveryRead,
    status_code=202,
)
def replay_delivery(
    delivery: DeliveryModel = Depends(get_delivery_or_404),
    db: Session = Depends(get_db),
):
    if delivery.status != DeliveryStatus.FAILED:
        raise HTTPException(
            status_code=409,
            detail="Only failed deliveries can be replayed",
        )

    delivery.status = DeliveryStatus.PENDING
    delivery.next_retry_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(delivery)

    return delivery