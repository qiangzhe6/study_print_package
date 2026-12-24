from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.models import User
from app.schemas.user import MiniProfileResponse, MiniProfileUpdate, MiniVisitRequest
from app.services.user_tracking import (
    hash_client_id,
    record_visit,
    update_user_profile,
    user_activity_counts,
)

router = APIRouter(prefix="/api/v1/mini/users", tags=["mini-users"])


def _profile_payload(db: Session, user: User, client_id: str) -> MiniProfileResponse:
    visit_count, print_count = user_activity_counts(db, user.id)
    return MiniProfileResponse(
        client_id=client_id,
        gender=user.gender,
        age=user.age,
        region=user.region,
        device_model=user.device_model,
        visit_count=visit_count,
        print_count=print_count,
    )


@router.post("/visit", response_model=MiniProfileResponse)
def report_mini_visit(request: MiniVisitRequest, db: Session = Depends(get_db)):
    user, _created = record_visit(
        db,
        request.client_id,
        device_model=request.device_model,
        gender=request.gender,
        age=request.age,
        region=request.region,
    )
    db.commit()
    return _profile_payload(db, user, request.client_id)


@router.post("/profile", response_model=MiniProfileResponse)
def save_mini_profile(request: MiniProfileUpdate, db: Session = Depends(get_db)):
    fields = request.model_dump(exclude_unset=True)
    fields.pop("client_id", None)
    user, _created = update_user_profile(db, request.client_id, fields)
    db.commit()
    return _profile_payload(db, user, request.client_id)


@router.get("/profile", response_model=MiniProfileResponse)
def get_mini_profile(
    client_id: str = Query(min_length=8, max_length=128),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter_by(client_id_hash=hash_client_id(client_id)).first()
    if user is None:
        return MiniProfileResponse(client_id=client_id)
    return _profile_payload(db, user, client_id)
