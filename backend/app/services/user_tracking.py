"""Anonymous mini-program user tracking helpers.

The mini program has no account system in V1.0.  Each installation keeps a
stable random ``client_id`` locally and sends it with requests; the backend
only stores its SHA-256 hash.  Optional profile fields (gender / age / region)
are supplied by the user on the profile page and can always be left empty.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from fastapi import Request
from sqlalchemy.orm import Session

from app.models.models import MiniUserVisit, User

ALLOWED_GENDERS = {"男", "女", "保密"}
UNSET = object()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def normalize_text(value, limit: int) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return text[:limit]


def hash_client_id(client_id: str) -> str:
    return hashlib.sha256(client_id.strip().encode("utf-8")).hexdigest()


def extract_client_id(request: Request | None = None, payload: dict | None = None) -> str | None:
    value = None
    if isinstance(payload, dict):
        value = payload.get("client_id")
    if not value and request is not None:
        value = request.headers.get("x-client-id") or request.query_params.get("client_id")
    if value is None:
        return None
    text = str(value).strip()
    if len(text) < 8 or len(text) > 128:
        return None
    return text


def get_or_create_user(
    db: Session,
    client_id: str,
    *,
    device_model: str | None = None,
    touch: bool = True,
) -> tuple[User, bool]:
    digest = hash_client_id(client_id)
    user = db.query(User).filter_by(client_id_hash=digest).first()
    now = utcnow()
    model = normalize_text(device_model, 120)
    created = False
    if user is None:
        user = User(
            client_id_hash=digest,
            status="active",
            created_at=now,
            last_active_at=now if touch else None,
            device_model=model,
        )
        db.add(user)
        db.flush()
        created = True
    else:
        if touch:
            user.last_active_at = now
        if model:
            user.device_model = model
    return user, created


def apply_profile_fields(
    user: User,
    *,
    gender=UNSET,
    age=UNSET,
    region=UNSET,
    device_model=UNSET,
) -> None:
    if gender is not UNSET:
        user.gender = gender if gender in ALLOWED_GENDERS else None
    if age is not UNSET:
        user.age = int(age) if age is not None else None
    if region is not UNSET:
        user.region = normalize_text(region, 120)
    if device_model is not UNSET:
        model = normalize_text(device_model, 120)
        if model:
            user.device_model = model


def resolve_user(
    db: Session,
    request: Request | None = None,
    payload: dict | None = None,
    *,
    touch: bool = True,
) -> User | None:
    """Resolve an optional mini-program user from a request payload or header."""
    client_id = extract_client_id(request, payload)
    if not client_id:
        return None
    device_model = None
    if isinstance(payload, dict):
        device_model = payload.get("device_model")
    user, _created = get_or_create_user(db, client_id, device_model=device_model, touch=touch)
    return user


def record_visit(db: Session, client_id: str, *, device_model=None, gender=UNSET, age=UNSET, region=UNSET):
    user, created = get_or_create_user(db, client_id, device_model=device_model, touch=True)
    apply_profile_fields(user, gender=gender, age=age, region=region)
    user.last_active_at = utcnow()
    db.add(
        MiniUserVisit(
            user_id=user.id,
            visited_at=utcnow(),
            device_model=normalize_text(device_model, 120) or user.device_model,
        )
    )
    db.flush()
    return user, created


def update_user_profile(db: Session, client_id: str, fields: dict, *, empty_value=UNSET):
    device_model = fields.get("device_model", UNSET)
    user, created = get_or_create_user(
        db,
        client_id,
        device_model=device_model if device_model is not UNSET else None,
        touch=False,
    )
    apply_profile_fields(
        user,
        gender=fields.get("gender", UNSET),
        age=fields.get("age", UNSET),
        region=fields.get("region", UNSET),
        device_model=fields.get("device_model", UNSET),
    )
    db.flush()
    return user, created


def user_activity_counts(db: Session, user_id: int) -> tuple[int, int]:
    visit_count = db.query(MiniUserVisit).filter_by(user_id=user_id).count()
    from app.models.models import PrintJob

    print_count = (
        db.query(PrintJob)
        .filter(PrintJob.user_id == user_id, PrintJob.status.in_(("completed", "expired")))
        .count()
    )
    return visit_count, print_count
