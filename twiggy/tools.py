"""One typed contract shared by MCP discovery, HTTP and domain dispatch."""

from typing import Literal

from mcp import types
from mcp.server import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from pydantic import BaseModel, Field, TypeAdapter
from starlette.concurrency import run_in_threadpool

from .auth import Diet, Strict, credential, identify
from .commerce import run
from .db import Session


def field(description, default=None, **limits):
    return Field(default, description=description, **limits)


ALLERGENS = (
    "Any of peanut, tree_nut, shellfish, gluten, egg, dairy, soy. Adds to the saved profile."
)


class Filters(Strict):
    query: str | None = field("Dish, cuisine or restaurant words, such as 'masala dosa'.")
    cuisine: str | None = field("Such as South Indian, North Indian, Chinese or Desserts.")
    city: str | None = field("Defaults to the profile city. Other cities return nothing.")
    veg_only: bool = field("Only vegetarian dishes.", False)
    diet: Diet | None = field("Stricter diet for this search. Cannot relax the profile.")
    exclude_allergens: list[str] | None = field(ALLERGENS)
    max_price: float | None = field("Highest price of one portion in INR, inclusive.")
    min_rating: float | None = field("Lowest restaurant rating out of 5.")
    max_eta_minutes: int | None = field("Longest preparation plus travel time in minutes.")
    min_spice: int | None = field("Lowest spice level. Use 4 for spicy food.")
    max_spice: int | None = field("Highest spice level. Use 2 for mild food.")


class Menu(Filters):
    restaurant_id: str = Field(description="Such as R001.")


class Rules(Strict):
    diet: Diet | None = field("Stricter diet for this cart.")
    exclude_allergens: list[str] | None = field(ALLERGENS)
    max_total: float | None = field("Highest cart total in INR, inclusive.")
    max_eta_minutes: int | None = field("Longest acceptable delivery time in minutes.")


class Revision(Strict):
    expected_revision: int | None = field(
        "Reject the call if the cart changed since this revision."
    )


class Edit(Revision):
    dish_id: str = Field(description="Such as D0001.")
    restaurant_id: str | None = field("Optional check that the dish belongs to this restaurant.")
    quantity: int | None = field(
        "Portions. Defaults to 1. A swap keeps the old quantity.", ge=1, le=1000, strict=True
    )
    operation: Literal["add", "remove", "set", "swap", "replace_cart"] = field(
        "add increases the quantity and set overwrites it. replace_cart empties the cart first.",
        "add",
    )
    constraints: Rules | None = field("Limits the user stated for this order. They persist.")
    replace_dish_id: str | None = field("For swap, the dish to take out.")
    request_id: str | None = field("Unique ID that makes a retry safe.")


class Place(Strict):
    confirmation_id: str = Field(description="From preview_order, after the user approves.")
    extra_confirmed: bool = field("True only for the second approval above ₹2,000.", False)


class Track(Strict):
    order_id: str


class Error(BaseModel):
    error: str
    message: str


class Item(BaseModel):
    dish_id: str
    name: str
    price: int
    eta_minutes: int
    spice_level: int
    allergens: list[str]
    veg_type: str
    jain_friendly: bool


class Line(Item):
    quantity: int
    line_total: int


class Restaurant(BaseModel):
    restaurant_id: str
    name: str
    rating: float
    cuisine: str
    is_open: bool
    dishes: list[Item]


class Results(BaseModel):
    restaurants: list[Restaurant]


class Cart(BaseModel):
    revision: int
    restaurant_id: str | None
    total: int
    eta_minutes: int
    lines: list[Line]
    blockers: list[str]


class Preview(Cart):
    confirmation_id: str
    requires_extra_confirmation: bool
    expires_at: float
    address: str


class Order(BaseModel):
    order_id: str
    status: str
    items: list[Line]
    total: int


contracts = {
    "search_restaurants": (
        Filters,
        Results,
        "Find open restaurants with dishes matching the profile and every filter. Prices in INR.",
    ),
    "get_menu": (Menu, Restaurant, "Read menu and eligibility. Only select eligible dishes."),
    "add_to_cart": (
        Edit,
        Cart,
        "Edit a single-restaurant cart. Pass tighter user constraints and a unique request_id. Ask before replace_cart.",
    ),
    "view_cart": (Strict, Cart, "Inspect the current cart and blockers."),
    "preview_order": (
        Revision,
        Preview,
        "Show the full quote and ask for explicit approval. Expires after five minutes.",
    ),
    "place_order": (
        Place,
        Order | Preview,
        "Use preview ID only after approval. If a new confirmation_id is returned, ask again and use the new ID with extra_confirmed=true.",
    ),
    "track_order": (Track, Order, "Read delivery status for an owned order."),
    "cancel_order": (Track, Order, "Cancel a placed or accepted order."),
}


class Activity:
    """Counts possible order changes, so idle loops can skip the database. One worker only."""

    version = 0


def execute(raw, name, args):
    with Session.begin() as db:
        user = identify(db, raw, True)
        result = run(db, user, name, args)
    if name in ("place_order", "cancel_order", "track_order"):
        Activity.version += 1
    return result


server = Server("Twiggy")
manager = StreamableHTTPSessionManager(
    server, json_response=True, stateless=True, max_request_body_size=65536
)
catalog = [
    types.Tool(
        name=name,
        description=desc,
        inputSchema=params.model_json_schema(),
        outputSchema={"type": "object", **TypeAdapter(result | Error).json_schema()},
    )
    for name, (params, result, desc) in contracts.items()
]


@server.list_tools()
async def tools():
    return catalog


@server.call_tool()
async def dispatch(name, arguments):
    args = contracts[name][0].model_validate(arguments).model_dump(exclude_none=True)
    return await run_in_threadpool(execute, credential(server.request_context.request), name, args)
