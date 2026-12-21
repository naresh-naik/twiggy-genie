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


class Filters(Strict):
    query: str | None = None
    cuisine: str | None = None
    city: str | None = None
    veg_only: bool = False
    diet: Diet | None = None
    exclude_allergens: list[str] | None = None
    max_price: float | None = None
    min_rating: float | None = None
    max_eta_minutes: int | None = None
    min_spice: int | None = None
    max_spice: int | None = None


class Menu(Filters):
    restaurant_id: str


class Rules(Strict):
    diet: Diet | None = None
    exclude_allergens: list[str] | None = None
    max_total: float | None = None
    max_eta_minutes: int | None = None


class Revision(Strict):
    expected_revision: int | None = None


class Edit(Revision):
    dish_id: str
    restaurant_id: str | None = None
    quantity: int | None = Field(None, ge=1, le=1000, strict=True)
    operation: Literal["add", "remove", "set", "swap", "replace_cart"] = "add"
    constraints: Rules | None = None
    replace_dish_id: str | None = None
    request_id: str | None = None


class Place(Strict):
    confirmation_id: str
    extra_confirmed: bool = False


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


def execute(raw, name, args):
    with Session.begin() as db:
        user = identify(db, raw, True)
        return run(db, user, name, args)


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
