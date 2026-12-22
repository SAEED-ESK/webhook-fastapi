import time
import httpx

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from db.session import SessionLocal
from models import DeliveryModel, EventModel, EndpointModel
from models.delivery import DeliveryStatus


def claim_deliveries(db: Session):
    deliveries = db.scalars(
        select(DeliveryModel)
        .where(
            DeliveryModel.status == DeliveryStatus.PENDING,
            DeliveryModel.next_retry_at <= func.now(),
        )
        .order_by(DeliveryModel.next_retry_at)
        .limit(10)
        .with_for_update(skip_locked=True)
    ).all()

    for delivery in deliveries:
        delivery.status = DeliveryStatus.PROCESSING
        delivery.processing_started_at = func.now()

    db.commit()

    return deliveries

def send_webhook(db: Session, delivery: DeliveryModel):
    event = db.get(EventModel, delivery.event_id)
    endpoint = db.get(EndpointModel, delivery.endpoint_id)

    if not event or not endpoint:
        raise ValueError("Event or Endpoint not found")

    payload = {
        "event_id": str(event.id),
        "event_type": event.event_type,
        "payload": event.payload,
    }

    headers = {
        "X-Event-Id": str(event.id),
    }

    with httpx.Client(timeout=10.0) as client:
        response = client.post(
            endpoint.url,
            json=payload,
            headers=headers,
        )

    print(
        f"Delivery {delivery.id}: "
        f"HTTP {response.status_code}",
        flush=True,
    )

    return response.status_code

def record_result(
    db: Session,
    delivery: DeliveryModel,
    response_status: int | None = None,
    error: str | None = None,
):
    delivery.attempt_count += 1
    delivery.last_attempt_at = func.now()
    delivery.processing_started_at = None

    if error is not None:
        delivery.status = DeliveryStatus.FAILED
        delivery.last_response_status = None
        delivery.last_error = error

    elif 200 <= response_status < 300:
        delivery.status = DeliveryStatus.SUCCESS
        delivery.last_response_status = response_status
        delivery.last_error = None

    else:
        delivery.status = DeliveryStatus.FAILED
        delivery.last_response_status = response_status
        delivery.last_error = None

    db.commit()

def main():
    while True:
        db = SessionLocal()

        try:
            deliveries = claim_deliveries(db)

            print(f"Claimed {len(deliveries)} deliveries", flush=True)

            for delivery in deliveries:
                try:
                    status_code = send_webhook(db, delivery)
                    record_result(db, delivery, response_status=status_code)

                except Exception as e:
                    db.rollback()
                    record_result(db, delivery, error=str(e))

        except Exception as e:
            db.rollback()
            print(f"Worker error: {e}", flush=True)

        finally:
            db.close()

        time.sleep(2)


if __name__ == "__main__":
    main()
