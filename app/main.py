import time
import hmac

from fastapi import FastAPI, HTTPException, Request, Body
from api.v1.endpoints.endpoint import router as endpoints_router
from api.v1.endpoints.event import router as events_router
from api.v1.endpoints.delivery import router as deliveries_router

from core.security import sign_payload
from core.config import settings

app = FastAPI()

@app.get("/health")
def health():
    return {"status": "ok", "v": "2"}



@app.post("/debug/ok")
def debug_ok(payload: dict = Body(...)):
    print(f"Received webhook: {payload}", flush=True)
    return {"message": "Webhook received successfully"}

@app.post("/debug/fail")
def debug_fail(payload: dict = Body(...)):
    raise HTTPException(
        status_code=500,
        detail="Intentional test failure",
    )
@app.post("/debug/verify")
async def debug_verify(request: Request):
    # دریافت بدنه خام درخواست
    body = await request.body()

    # دریافت هدرها
    timestamp_header = request.headers.get("X-Timestamp")
    signature_header = request.headers.get("X-Signature")

    if not timestamp_header or not signature_header:
        raise HTTPException(
            status_code=401,
            detail="Missing signature headers",
        )

    # بررسی معتبر بودن Timestamp
    try:
        timestamp = int(timestamp_header)
    except ValueError:
        raise HTTPException(
            status_code=401,
            detail="Invalid timestamp",
        )

    # بررسی اختلاف زمانی حداکثر ۵ دقیقه
    if abs(int(time.time()) - timestamp) > 300:
        raise HTTPException(
            status_code=401,
            detail="Timestamp expired",
        )

    # محاسبه مجدد امضا
    expected_signature = sign_payload(
        settings.DEBUG_WEBHOOK_SECRET,
        timestamp,
        body,
    )

    # بررسی امضا
    received_signature = signature_header.removeprefix("sha256=")

    if not hmac.compare_digest(
        expected_signature,
        received_signature,
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid signature",
        )

    return {"message": "Signature verified successfully"}

app.include_router(
    endpoints_router,
    prefix="/api/v1/endpoints",
    tags=["Endpoints"]
)

app.include_router(
    events_router,
    prefix="/api/v1/events",
    tags=["Events"],
)
app.include_router(
    deliveries_router,
    prefix="/api/v1/deliveries",
    tags=["Deliveries"],
)