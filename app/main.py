from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from db.session import get_db

app = FastAPI()

@app.get("/health")
def health():
    return {"status": "ok", "v": "2"}

@app.get("/health/db")
def check_db(db: Session = Depends(get_db)):
    result = db.execute(text("SELECT 1"))

    return {
        "database": "connected",
        "result": result.scalar()
    }