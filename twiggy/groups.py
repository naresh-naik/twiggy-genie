"""A revocable capability permits additions only. The host owns checkout."""

import secrets
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field
from sqlalchemy import select

from . import commerce as c
from .auth import Strict, credential, digest, identify
from .db import Session, User

router = APIRouter(prefix="/api/groups")


class Invite(Strict):
    token: str = Field(min_length=32, max_length=100)


class Addition(Invite):
    dish_id: str
    quantity: int = Field(ge=1, le=10, strict=True)
    revision: int


@router.post("")
def create(request: Request):
    with Session.begin() as db:
        host = identify(db, credential(request), True)
        cart = db.get(c.Cart, host.id)
        if not cart or not cart.quantities:
            raise HTTPException(409, "Start a cart before inviting guests.")
        token = secrets.token_urlsafe(32)
        cart.invite = digest(token)
        cart.until = time.time() + 1800
        return {"token": token, "expires_at": cart.until}


@router.delete("")
def revoke(request: Request):
    with Session.begin() as db:
        host = identify(db, credential(request), True)
        cart = db.get(c.Cart, host.id)
        if cart:
            cart.invite = None
        return {"ok": True}


def visit(request, body):
    with Session.begin() as db:
        guest = identify(db, credential(request))
        key = digest(body.token)
        owner = db.scalar(select(c.Cart.owner).where(c.Cart.invite == key))
        if not owner:
            raise HTTPException(404, "Inactive invitation")
        users = {
            u.id: u
            for u in db.scalars(
                select(User)
                .where(User.id.in_([owner, guest.id]))
                .order_by(User.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        }
        host = users[owner]
        cart = db.get(c.Cart, owner, with_for_update=True)
        if cart.invite != key or cart.until <= time.time() or not cart.quantities:
            raise HTTPException(404, "Inactive invitation")
        if guest.id == owner or guest.profile["city"] != host.profile["city"]:
            raise HTTPException(403, "Use a different guest account in the same city.")
        rules = {"diet": guest.profile["diet"], "exclude_allergens": guest.profile["allergens"]}
        combined = c.tighten(cart.constraints, rules)
        view = c.quote(db, host.profile, cart.quantities, combined, cart.revision)
        if view["blockers"]:
            raise HTTPException(409, "This group cart is incompatible with your profile.")
        if isinstance(body, Addition):
            result = c.run(
                db,
                host,
                "add_to_cart",
                dict(
                    dish_id=body.dish_id,
                    quantity=body.quantity,
                    expected_revision=body.revision,
                    constraints=rules,
                ),
            )
            if result.get("error"):
                raise HTTPException(409, "Cart changed or item unavailable.")
            return {"ok": True}
        menu = c.search(db, host.profile, {"restaurant_id": view["restaurant_id"]}, menu=True)
        # The current cart is already valid. Check only the incremental line for display.
        # The write path above always requotes the entire cart under lock.
        policy = c.policy(host.profile, combined)
        fields = ("dish_id", "name", "price", "veg_type", "spice_level", "allergens")
        available = [
            {
                **{field: item[field] for field in fields},
                "max_quantity": min(
                    10,
                    (policy["max_total"] - view["total"]) // item["price"],
                    1000 - cart.quantities.get(item["dish_id"], 0),
                ),
            }
            for item in menu["dishes"]
            if item["eligible"]
            and not c.blockers(item, policy)
            and item["price"] + view["total"] <= policy["max_total"]
            and item["eta_minutes"] <= policy.get("max_eta_minutes", float("inf"))
            and cart.quantities.get(item["dish_id"], 0) < 1000
        ]
        return {"restaurant_name": menu["name"], "revision": cart.revision, "dishes": available}


@router.post("/menu")
def menu(request: Request, body: Invite):
    return visit(request, body)


@router.post("/add")
def add(request: Request, body: Addition):
    return visit(request, body)
