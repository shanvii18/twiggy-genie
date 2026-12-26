"""Sign up, log in, profile, and the test-token endpoint used by the contest's hidden tests."""
import secrets

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .schemas import CITY_CENTRES, EvalProfile, LoginIn, ProfileOut, ProfilePatch, SignupIn, TokenOut
from .security import create_token, hash_password, read_token, verify_password

router = APIRouter(prefix="/api")
bearer = HTTPBearer(auto_error=False)
# Checked when the email does not exist, so both failures take the same time.
_DUMMY_HASH = hash_password(secrets.token_hex(8))


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User:
    """The user comes only from the token, never from the request body."""
    user_id = read_token(creds.credentials) if creds else None
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(401, "Log in first", headers={"WWW-Authenticate": "Bearer"})
    return user


@router.post("/auth/signup", response_model=TokenOut, status_code=201)
def signup(body: SignupIn, db: Session = Depends(get_db)):
    fields = body.model_dump(exclude={"password", "email"})
    lat, lng = CITY_CENTRES[body.city]
    user = User(
        email=body.email.lower(), password_hash=hash_password(body.password), lat=lat, lng=lng, **fields
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This email is already registered")
    return TokenOut(token=create_token(user.id))


@router.post("/auth/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    stored = user.password_hash if user and user.password_hash else _DUMMY_HASH
    if not verify_password(body.password, stored) or user is None:
        raise HTTPException(401, "Wrong email or password")
    return TokenOut(token=create_token(user.id))


@router.get("/profile", response_model=ProfileOut)
def get_profile(user: User = Depends(current_user)):
    return user


@router.patch("/profile", response_model=ProfileOut)
def update_profile(
    body: ProfilePatch, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    user.lat, user.lng = CITY_CENTRES[user.city]
    db.commit()
    return user


@router.post("/eval/token", response_model=TokenOut)
def eval_token(body: EvalProfile, db: Session = Depends(get_db)):
    """Public by contract. It only ever creates a new empty user, never opens an existing one."""
    lat, lng = CITY_CENTRES[body.city]
    user = User(
        email=f"eval-{secrets.token_hex(12)}@eval.invalid",
        address=f"Test address, {body.city}", lat=lat, lng=lng, **body.model_dump(),
    )
    db.add(user)
    db.commit()
    return TokenOut(token=create_token(user.id))
