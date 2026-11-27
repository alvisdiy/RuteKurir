import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.geo import make_point
from app.models.depot import Depot
from app.models.user import User
from app.schemas.depot import DepotCreate, DepotRead, DepotUpdate

router = APIRouter(prefix="/api/depots", tags=["depots"])


def _get_owned_depot(db: Session, depot_id: uuid.UUID, user_id: uuid.UUID) -> Depot:
    depot = db.scalar(
        select(Depot).where(Depot.id == depot_id, Depot.user_id == user_id)
    )
    if depot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Depot not found"
        )
    return depot


@router.get("", response_model=list[DepotRead])
def list_depots(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DepotRead]:
    depots = db.scalars(
        select(Depot)
        .where(Depot.user_id == current_user.id)
        .order_by(Depot.created_at.desc())
    ).all()
    return [DepotRead.from_orm_model(depot) for depot in depots]


@router.post("", response_model=DepotRead, status_code=status.HTTP_201_CREATED)
def create_depot(
    payload: DepotCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DepotRead:
    location = (
        make_point(payload.latitude, payload.longitude)
        if payload.latitude is not None and payload.longitude is not None
        else None
    )
    depot = Depot(
        user_id=current_user.id,
        name=payload.name,
        address=payload.address,
        location=location,
    )
    db.add(depot)
    db.commit()
    db.refresh(depot)
    return DepotRead.from_orm_model(depot)


@router.get("/{depot_id}", response_model=DepotRead)
def get_depot(
    depot_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DepotRead:
    depot = _get_owned_depot(db, depot_id, current_user.id)
    return DepotRead.from_orm_model(depot)


@router.put("/{depot_id}", response_model=DepotRead)
def update_depot(
    depot_id: uuid.UUID,
    payload: DepotUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DepotRead:
    depot = _get_owned_depot(db, depot_id, current_user.id)
    if payload.name is not None:
        depot.name = payload.name
    if payload.address is not None:
        depot.address = payload.address
    if payload.latitude is not None and payload.longitude is not None:
        depot.location = make_point(payload.latitude, payload.longitude)

    db.commit()
    db.refresh(depot)
    return DepotRead.from_orm_model(depot)


@router.delete("/{depot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_depot(
    depot_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    depot = _get_owned_depot(db, depot_id, current_user.id)
    db.delete(depot)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
