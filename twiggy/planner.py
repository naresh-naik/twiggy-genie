"""Optional language model. It fills in a small form and never acts, approves or sees tool results."""

import logging
import os
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, create_model

GROQ = "https://api.groq.com/openai/v1"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai"
PROMPT = """Translate one message to a food ordering app into the form. Never answer it.
order: they want a dish or cuisine. Descriptions, synonyms and regional names count. Pick the
listed item that is the same food or the nearest kind of it. They will be asked to confirm it.
set_quantity, remove, swap: they change something already in the cart. Name it in cart_item.
view_cart: they ask what is in the cart or what it costs.
clarify: anything else, including approval, payment, or food unlike every listed item.
Set restriction to true if they mention any allergy, diet, religion, health need or food to avoid.
Use 0 for a number and "none" for an item or spice level they did not state."""


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["order", "set_quantity", "remove", "swap", "view_cart", "clarify"]
    restriction: bool
    quantity: int = Field(ge=0, le=100)
    max_price: int = Field(ge=0, le=100_000)
    max_minutes: int = Field(ge=0, le=600)
    spice: Literal["none", "mild", "spicy"]


def form(foods, cart):
    """Restrict items to the catalogue vocabulary and to what is actually in the cart."""
    return create_model(
        "Request",
        __base__=Form,
        item=(Literal[("none", *foods)], ...),
        cart_item=(Literal[("none", *cart)], ...),
    )


def command(r):
    """Rewrite the form as a plain request. The ordinary rules then parse and check it."""
    if r.restriction or r.action == "clarify":
        return None
    if r.action == "view_cart":
        return "view cart"
    if r.action == "order":
        if r.item == "none":
            return None
        parts = [f"order {r.quantity or 1} {r.item}"]
        if r.spice != "none":
            parts.append(r.spice)
        if r.max_price:
            parts.append(f"up to ₹{r.max_price}")
        if r.max_minutes:
            parts.append(f"in {r.max_minutes} min")
        return " ".join(parts)
    if r.cart_item == "none":
        return None
    if r.action == "remove":
        return f"remove {r.cart_item}"
    if r.action == "set_quantity":
        return f"make it {r.quantity} {r.cart_item}" if r.quantity else None
    if r.item != "none":
        return f"replace {r.cart_item} with {r.item}"
    return f"less spicy {r.cart_item}" if r.spice == "mild" else None


def providers():
    """Try Gemini, then Groq, then a local server. Each needs its own setting."""
    env = os.environ.get
    if key := env("GEMINI_API_KEY"):
        yield "Gemini", GEMINI, key, env("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if key := env("GROQ_API_KEY"):
        yield "Groq", GROQ, key, env("GROQ_MODEL", "openai/gpt-oss-120b")
    if url := env("TWIGGY_MODEL_URL"):
        yield "Local model", url.rstrip("/"), "local", "twiggy-local"


async def plan(text, state, foods, cart):
    """Return a plain request, or None when no model gives a usable answer."""
    schema = form(foods, cart)
    for name, base, key, model in providers():
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": PROMPT},
                {"role": "user", "content": text},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "request",
                    "strict": True,
                    "schema": schema.model_json_schema(),
                },
            },
        }
        if name == "Local model":
            payload |= {"temperature": 0, "max_tokens": 150}
        else:
            payload["reasoning_effort"] = "low"
        try:
            async with httpx.AsyncClient(timeout=35 if key == "local" else 6) as client:
                response = await client.post(
                    base + "/chat/completions",
                    json=payload,
                    headers={"Authorization": "Bearer " + key},
                )
            result = response.raise_for_status().json()
            state["usage"] = result.get("usage")
            request = schema.model_validate_json(result["choices"][0]["message"]["content"])
        except (ValueError, TypeError, KeyError, IndexError, httpx.HTTPError) as exc:
            # Never log the message or the key. A rate limit or outage moves on to the next model.
            code = getattr(getattr(exc, "response", None), "status_code", "")
            logging.getLogger(__name__).warning("%s: %s %s", name, type(exc).__name__, code)
            continue
        state["planner"] = name
        return command(request)
    return None
