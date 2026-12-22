from fastapi import FastAPI, HTTPException
from api.v1.endpoints.endpoint import router as endpoints_router
from api.v1.endpoints.event import router as events_router

app = FastAPI()

@app.get("/health")
def health():
    return {"status": "ok", "v": "2"}

from fastapi import Body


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