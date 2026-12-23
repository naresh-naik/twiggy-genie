import hashlib
import os
import secrets
import time
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from .commerce import Rejected, allergens
from .db import Session, Token, User

router = APIRouter(prefix="/api")
hasher = PasswordHasher()
# Verified for unknown emails so response time does not reveal who has an account.
DECOY = hasher.hash(secrets.token_urlsafe(16))
pins = {
    "Bengaluru": (12.9716, 77.5946),
    "Pune": (18.5204, 73.8567),
    "Delhi": (28.6139, 77.209),
    "Mumbai": (19.076, 72.8777),
    "Chennai": (13.0827, 80.2707),
    "Hyderabad": (17.385, 78.4867),
}
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Profile(Strict):
    city: str
    diet: Diet
    allergens: list[str] = Field(default_factory=list, max_length=32)
    budget: int = Field(default=500, gt=0, le=1000000)
    address: str = Field(default="", max_length=300)
    lat: float | None = Field(None, ge=-90, le=90)
    lng: float | None = Field(None, ge=-180, le=180)

    def normalized(self):
        if self.city not in pins or (self.lat is None) != (self.lng is None):
            raise HTTPException(
                422, "Select a supported city and provide both coordinates or neither."
            )
        try:
            tags = sorted(allergens(self.allergens))
        except Rejected:
            raise HTTPException(422, "Unknown allergen. We cannot verify this restriction.")
        lat, lng = pins[self.city] if self.lat is None else (self.lat, self.lng)
        return self.model_dump() | dict(
            lat=lat, lng=lng, allergens=tags, address=self.address or self.city
        )


class Login(Strict):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=254)
    password: str = Field(min_length=8, max_length=256)


class Signup(Login):
    profile: Profile


def digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def issue(db, user):
    db.flush()
    raw = secrets.token_urlsafe(32)
    db.add(Token(digest=digest(raw), user_id=user.id, expires=time.time() + 86400))
    return raw


def credential(request: Request):
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:]
    return request.cookies.get("twiggy", "")


def identify(db, raw, lock=False):
    stmt = select(User).join(Token).where(Token.digest == digest(raw), Token.expires > time.time())
    user = db.scalar(stmt.with_for_update() if lock else stmt)
    if user is None:
        raise HTTPException(401, "Sign in again", headers={"WWW-Authenticate": "Bearer"})
    return user


@router.post("/eval/token")
def evaluate(profile: Profile):
    with Session.begin() as db:
        user = User(profile=profile.normalized())
        db.add(user)
        return {"token": issue(db, user)}


def signed_in(db, user, request, response):
    response.set_cookie(
        "twiggy",
        issue(db, user),
        max_age=86400,
        httponly=True,
        secure=request.url.scheme == "https"
        or os.getenv("PUBLIC_ORIGIN", "").startswith("https://"),
        samesite="strict",
    )
    return user.profile


@router.post("/signup")
def signup(body: Signup, request: Request, response: Response):
    try:
        with Session.begin() as db:
            user = User(
                email=body.email.lower(),
                password=hasher.hash(body.password),
                profile=body.profile.normalized(),
            )
            db.add(user)
            return signed_in(db, user, request, response)
    except IntegrityError:
        raise HTTPException(409, "Email already registered.")


@router.post("/login")
def login(body: Login, request: Request, response: Response):
    with Session.begin() as db:
        user = db.scalar(select(User).where(User.email == body.email.lower()))
        try:
            if hasher.verify(user.password if user else DECOY, body.password) and user:
                return signed_in(db, user, request, response)
        except VerificationError:
            pass
        raise HTTPException(401, "Invalid email or password.")


@router.post("/logout")
def logout(request: Request, response: Response):
    with Session.begin() as db:
        db.execute(delete(Token).where(Token.digest == digest(credential(request))))
    response.delete_cookie("twiggy")
    return {"ok": True}


@router.post("/token")
def new_token(request: Request):
    with Session.begin() as db:
        return {"token": issue(db, identify(db, credential(request)))}


@router.get("/profile")
def profile(request: Request):
    with Session() as db:
        return identify(db, credential(request)).profile


@router.patch("/profile")
def update(body: dict, request: Request):
    with Session.begin() as db:
        user = identify(db, credential(request), True)
        if "city" in body and body["city"] != user.profile["city"]:
            body.setdefault("lat", None)
            body.setdefault("lng", None)
        try:
            user.profile = Profile.model_validate(user.profile | body).normalized()
        except ValueError:
            raise HTTPException(422, "Invalid profile")
        user.revision += 1
        user.state = {}
        return user.profile
