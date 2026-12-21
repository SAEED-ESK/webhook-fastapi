from fastapi import FastAPI
from api.v1.endpoints.endpoint import router as endpoints_router
from api.v1.endpoints.event import router as events_router

app = FastAPI()

@app.get("/health")
def health():
    return {"status": "ok", "v": "2"}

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