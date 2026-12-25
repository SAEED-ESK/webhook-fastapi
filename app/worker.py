import time
import httpx
import random
import json

from datetime import datetime, timezone, timedelta

from sqlalchemy import select, func, update
from sqlalchemy.orm import Session

from db.session import SessionLocal
from models import DeliveryModel, EventModel, EndpointModel, DeliveryAttemptModel
from models.delivery import DeliveryStatus
from core.security import sign_payload

RETRY_DELAYS_SECONDS = [30, 120, 600, 3600]
MAX_ATTEMPTS = 5
PROCESSING_TIMEOUT_SECONDS = 300
RECOVERY_INTERVAL_SECONDS = 30


class PermanentDeliveryError(Exception):
    pass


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
        raise PermanentDeliveryError("Event or Endpoint not found")

    payload = {
        "event_id": str(event.id),
        "event_type": event.event_type,
        "payload": event.payload,
    }

    # ساخت دقیق بدنه درخواست
    body = json.dumps(
        payload,
        separators=(",", ":"),
    ).encode("utf-8")

    # زمان جدید در هر تلاش
    timestamp = int(time.time())

    # محاسبه امضا
    signature = sign_payload(
        endpoint.secret,
        timestamp,
        body,
    )

    headers = {
        "X-Timestamp": str(timestamp),
        "X-Signature": f"sha256={signature}",
        "X-Event-Id": str(event.id),
        "Content-Type": "application/json",
    }

    with httpx.Client(timeout=10.0) as client:
        response = client.post(
            endpoint.url,
            content=body,
            headers=headers,
        )

    return response.status_code, response.text


def calculate_delay(attempt_count: int) -> int:
    base_delay = RETRY_DELAYS_SECONDS[attempt_count - 1]

    jitter = random.uniform(0.8, 1.2)

    return int(base_delay * jitter)


def is_retryable(
    response_status: int | None,
    error: str | None,
) -> bool:

    # خطای شبکه یا Timeout
    if error is not None:
        return True

    if response_status is None:
        return False

    # پاسخ‌های 408 و 429
    if response_status in (408, 429):
        return True

    # تمام پاسخ‌های 5xx
    if 500 <= response_status < 600:
        return True

    return False

def record_result(
    db: Session,
    delivery: DeliveryModel,
    duration_ms: int,
    response_status: int | None = None,
    response_body: str | None = None,
    error: str | None = None,
    permanent: bool = False,
):
    delivery.attempt_count += 1
    delivery.last_attempt_at = func.now()
    delivery.processing_started_at = None
    delivery.last_response_status = response_status
    delivery.last_error = error

    # خطای دائمی: بدون Retry
    if permanent:
        delivery.status = DeliveryStatus.FAILED

    # پاسخ موفق
    elif error is None and response_status is not None and 200 <= response_status < 300:
        delivery.status = DeliveryStatus.SUCCESS

    # شکست قابل Retry و هنوز کمتر از حداکثر تلاش
    elif is_retryable(response_status, error) and delivery.attempt_count < MAX_ATTEMPTS:
        delivery.status = DeliveryStatus.PENDING

        delay = calculate_delay(delivery.attempt_count)

        delivery.next_retry_at = (
            datetime.now(timezone.utc)
            + timedelta(seconds=delay)
        )

    # شکست نهایی
    else:
        delivery.status = DeliveryStatus.FAILED

    attempt = DeliveryAttemptModel(
        delivery_id=delivery.id,
        attempt_number=delivery.attempt_count,
        response_status=response_status,
        response_body=response_body[:1000] if response_body else None,
        error=error if error is not None else (
            f"HTTP {response_status}"
            if response_status is not None and not 200 <= response_status < 300
            else None
        ),
        duration_ms=duration_ms,
    )

    db.add(attempt)
    db.commit()

def recover_stuck_deliveries(db: Session) -> int:
    result = db.execute(
        update(DeliveryModel)
        .where(
            DeliveryModel.status == DeliveryStatus.PROCESSING,
            DeliveryModel.processing_started_at
            < func.now() - timedelta(seconds=PROCESSING_TIMEOUT_SECONDS),
        )
        .values(
            status=DeliveryStatus.PENDING,
            processing_started_at=None,
            next_retry_at=func.now(),
        )
        .execution_options(synchronize_session=False)
    )

    recovered_count = result.rowcount or 0
    db.commit()

    return recovered_count

def main():
    last_recovery_check = time.monotonic()

    while True:
        db = SessionLocal()

        try:
            # بررسی Deliveryهای گیرکرده، هر ۳۰ ثانیه
            now = time.monotonic()

            if now - last_recovery_check >= RECOVERY_INTERVAL_SECONDS:
                recovered_count = recover_stuck_deliveries(db)

                if recovered_count > 0:
                    print(
                        f"Recovered {recovered_count} stuck deliveries",
                        flush=True,
                    )

                last_recovery_check = now

            deliveries = claim_deliveries(db)

            print(f"Claimed {len(deliveries)} deliveries", flush=True)

            for delivery in deliveries:
                started_at = time.perf_counter()
                permanent = False

                try:
                    status_code, response_body = send_webhook(db, delivery)
                    error = None

                except Exception as e:
                    db.rollback()
                    status_code = None
                    response_body = None
                    error = f"{type(e).__name__}: {e}"

                    permanent = isinstance(e, PermanentDeliveryError)

                duration_ms = int(
                    (time.perf_counter() - started_at) * 1000
                )

                record_result(
                    db=db,
                    delivery=delivery,
                    duration_ms=duration_ms,
                    response_status=status_code,
                    response_body=response_body,
                    error=error,
                    permanent=permanent,
                )

                if error:
                    print(
                        f"Delivery {delivery.id} failed: {error}",
                        flush=True,
                    )
                else:
                    print(
                        f"Delivery {delivery.id}: HTTP {status_code} "
                        f"in {duration_ms}ms",
                        flush=True,
                    )

        except Exception as e:
            db.rollback()
            print(f"Worker error: {e}", flush=True)

        finally:
            db.close()

        time.sleep(2)

if __name__ == "__main__":
    main()