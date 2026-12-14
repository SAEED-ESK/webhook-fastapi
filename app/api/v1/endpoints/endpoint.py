
import secrets

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from db.session import get_db
from models.endpoint import EndpointModel
from schemas.endpoint import (
    EndpointCreate,
    EndpointUpdate,
    EndpointRead,
    EndpointCreated,
)

router = APIRouter()

def get_endpoint_or_404(
    endpoint_id: int,
    db: Session = Depends(get_db),
) -> EndpointModel:

    endpoint = db.get(EndpointModel, endpoint_id)

    if endpoint is None:
        raise HTTPException(
            status_code=404,
            detail="Endpoint not found",
        )

    return endpoint


# POST: Create Endpoint
@router.post("", response_model=EndpointCreated, status_code=201)
def create_endpoint(
    payload: EndpointCreate,
    db: Session = Depends(get_db),
):
    endpoint = EndpointModel(
        url=str(payload.url),
        secret=secrets.token_urlsafe(32),
        subscribed_event_types=payload.subscribed_event_types,
    )

    db.add(endpoint)
    db.commit()
    db.refresh(endpoint)

    return endpoint


# GET: Get all Endpoints
@router.get("", response_model=list[EndpointRead])
def get_endpoints(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = (
        select(EndpointModel)
        .order_by(EndpointModel.id)
        .offset(skip)
        .limit(limit)
    )

    endpoints = db.scalars(stmt).all()

    return endpoints


# GET: Get one Endpoint
@router.get("/{endpoint_id}", response_model=EndpointRead)
def get_endpoint(
    endpoint: EndpointModel = Depends(get_endpoint_or_404),
):
    return endpoint

@router.patch("/{endpoint_id}", response_model=EndpointRead)
def update_endpoint(
    payload: EndpointUpdate,
    endpoint: EndpointModel = Depends(get_endpoint_or_404),
    db: Session = Depends(get_db),
):
    update_data = payload.model_dump(exclude_unset=True)

    # Step 1: Validate all fields
    for field, value in update_data.items():
        if value is None:
            raise HTTPException(
                status_code=422,
                detail=f"{field} cannot be null",
            )

    # Step 2: Apply changes
    for field, value in update_data.items():
        if field == "url":
            value = str(value)

        setattr(endpoint, field, value)

    db.commit()
    db.refresh(endpoint)

    return endpoint

# DELETE: Delete Endpoint
@router.delete("/{endpoint_id}", status_code=204)
def delete_endpoint(
    endpoint: EndpointModel = Depends(get_endpoint_or_404),
    db: Session = Depends(get_db)
):
    if endpoint is None:
        raise HTTPException(
            status_code=404,
            detail="Endpoint not found",
        )

    db.delete(endpoint)
    db.commit()
