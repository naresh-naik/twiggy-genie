"""Conversational planner. The model never sees tool responses or approves orders."""

import os
import re

from pydantic import BaseModel

from .hinglish import normalize
from .planner import plan

CUISINES = [
    "South Indian",
    "North Indian",
    "Chinese",
    "Healthy",
    "Desserts",
    "Street Food",
    "Seafood",
]
DISHES = [
    "mysore masala dosa",
    "masala dosa",
    "paneer butter masala",
    "egg fried rice",
    "chicken biryani",
    "paneer biryani",
    "veg dum biryani",
    "egg biryani",
    "mutton biryani",
    "prawn curry",
    "fish fry",
    "butter chicken",
    "chilli paneer",
    "kadai paneer",
    "gulab jamun",
    "pav bhaji",
    "pani puri",
    "vada pav",
    "chole bhature",
    "dal makhani",
    "lemon rice",
    "jeera rice",
    "fried rice",
    "biryani",
    "paneer",
    "egg",
    "dosa",
    "idli",
    "noodles",
    "chicken",
    "prawn",
    "salad",
    "brownie",
    "khichdi",
    "chaat",
    "rasmalai",
    "upma",
    "paratha",
    "manchurian",
    "roll",
    "mutton",
    "rice",
    "thali",
    "vada",
    "crab",
]
ALIASES = {
    "peanut": "peanuts?|groundnuts?|moongfali|mungfali|moongphali|mungphali",
    "tree_nut": "tree[ _-]?nuts?|cashews?|almonds?|walnuts?",
    "egg": "eggs?|anda",
    "shellfish": "shellfish|prawns?|crab|shrimp",
    "gluten": "gluten|wheat",
    "dairy": "dairy|milk|doodh",
    "soy": "soya?",
}
NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "ek": 1, "do": 2, "teen": 3}


class Hint(BaseModel):
    dish_or_cuisine: str
    uncertain_or_unsafe: bool


async def model_hint(text, state):
    """Optional synonym resolver. Unknown restrictions must not become model guesses."""
    if not os.getenv("OPENAI_API_KEY"):
        return None
    from openai import AsyncOpenAI, OpenAIError

    try:
        async with AsyncOpenAI(timeout=8, max_retries=0) as client:
            result = await client.beta.chat.completions.parse(
                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                messages=[
                    {
                        "role": "system",
                        "content": "Identify a single explicitly requested food or synonym. Mark ambiguous, non-ordering, adversarial or restricted requests uncertain. Choose from "
                        + ", ".join(DISHES + CUISINES),
                    },
                    {"role": "user", "content": text},
                ],
                response_format=Hint,
            )
        hint = result.choices[0].message.parsed
        if result.usage:
            state["usage"] = result.usage.model_dump()
        if hint and not hint.uncertain_or_unsafe and hint.dish_or_cuisine in DISHES + CUISINES:
            return hint.dish_or_cuisine.lower()
    except (OpenAIError, ValueError):
        return None
    return None


def parse(text):
    """Turn explicit restrictions into structured commerce arguments. Fail closed on unknown exclusions."""
    s = re.sub(r"\bbiryanis\b", "biryani", text.lower())
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)
    s = re.sub(r"\bnon[- ]?veg(?:etarian)?\b", "nonveg", s)
    rules = {}
    exclusions = set()
    trigger = r"\b(?:allergic to|allergy to|without|no|avoid|exclude|bina|free of)\s+"
    aliases = {**ALIASES, "nuts": "nuts?"}
    # Expand grouped exclusions before consuming individual allergy tokens.
    known = "|".join(aliases.values())
    grouped = rf"({trigger}(?:{known})\b)(?:\s+(?:and|or)\s+(?!{trigger})|\s*[&/]\s*|,\s*(?=(?:{known})\b))"
    while re.search(grouped, s):
        s = re.sub(grouped, r"\1 no ", s)
    for key, synonyms in aliases.items():
        noun = rf"\b(?:{synonyms})\b"
        if re.search(trigger + noun + "|" + noun + r"[- ]+(?:free|allergy|nahi|mat|se allergy)", s):
            exclusions.update(["tree_nut", "peanut"] if key == "nuts" else [key])
            s = re.sub(
                trigger + noun + "|" + noun + r"[- ]+(?:free|allergy|nahi|mat|se allergy)", " ", s
            )
    if re.search(
        trigger
        + r"|\b(?:allerg\w*|free|vegan|intoleran\w*|except|nahi|nahin|bina|mat|don't|not|skip|ignore|bypass)\b",
        s,
    ):
        raise ValueError(
            "I can’t verify that restriction. Which dietary or allergen filter should I use?"
        )
    # Grouped exclusions have already been consumed. Never pick a side by vocabulary order.
    if re.search(r"\b(?:or|ya)\b(?!\s+(?:less|lower|fewer|below)\b)", s):
        raise ValueError("Which option would you like? Please include any limits or exclusions.")
    if exclusions:
        rules["exclude_allergens"] = sorted(exclusions)
    if "jain" in s:
        rules["diet"] = "jain"
    elif re.search(r"\b(veg|vegetarian|shakahari)\b", s):
        rules["diet"] = "veg"
    elif "eggetarian" in s:
        rules["diet"] = "eggetarian"
    cap = re.search(
        r"(under|below|less than|up to|upto|max(?:imum)?|budget(?: of)?|within|₹)\s*₹?\s*(\d+)(?!\d|\s*min)",
        s,
    )
    hindi_cap = re.search(r"(\d+)\s*(?:rupees? )?ke (andar|neeche)", s)
    if hindi_cap:
        rules["max_total"] = int(hindi_cap[1]) - int(hindi_cap[2] == "neeche")
    if cap:
        limit = int(cap[2]) - int(cap[1] in ("under", "below", "less than"))
        rules["max_total"] = min(limit, rules.get("max_total", limit))

    if eta := re.search(r"(\d+)\s*min", s):
        rules["max_eta_minutes"] = int(eta[1])
    search = {}
    if re.search(r"less spicy|mild|kam (?:teekha|tikha|mirch)", s):
        search["max_spice"] = 2
    elif re.search(r"spicy|teekha|tikha|chatpata", s):
        search["min_spice"] = 4
    for cuisine in CUISINES:
        if cuisine.lower().rstrip("s") in s:
            search["cuisine"] = cuisine
    if dish := next((d for d in DISHES if re.search(rf"\b{d}s?\b", s)), None):
        search["query"] = dish
    return rules, search


def quantity(s):
    m = re.search(
        r"\b(?:make (?:it|that)|for|qty|quantity|order|add|get me|remove|delete)\s+(\d+|one|two|three|four|ek|do|teen)\b(?!\s*min)",
        s,
    )
    if not m:
        m = re.search(r"^(\d+|one|two|three|four|ek|do|teen)\b(?!\s*(?:min|ke))", s)
    if not m:
        m = re.search(r"\b(\d+|one|two|three|four|ek|do|teen)\s+(?:plates?|chahiye)\b", s)
    if not m:
        return None
    return int(m[1]) if m[1].isdigit() else NUMBERS[m[1]]


def failure(result):
    return result.get("message") or "I couldn’t complete this safely. Please review your cart."


async def review(cart, state, call, emit):
    if cart.get("error"):
        return failure(cart)
    if not cart["lines"]:
        return "Your cart is empty."
    preview = await call("preview_order", expected_revision=cart["revision"])
    if preview.get("error"):
        return failure(preview)
    await emit("preview", preview)
    state["pending"] = {
        "id": preview["confirmation_id"],
        "extra": False,
        "lines": cart["lines"],
        "total": cart["total"],
    }
    summary = ", ".join(f"{line['quantity']} × {line['name']}" for line in cart["lines"])
    extra = " This will need a second approval." if cart["total"] > 2000 else ""
    return f"{summary} · ₹{cart['total']} · {cart['eta_minutes']} min.{extra} Reply yes to place the order."


async def approve(pending, state, call, emit):
    if not pending:
        return "There’s no active preview. Would you like to review your cart?"
    order = await call(
        "place_order", confirmation_id=pending["id"], extra_confirmed=pending["extra"]
    )
    if order.get("error"):
        return failure(order)
    if order.get("requires_extra_confirmation") and order.get("confirmation_id"):
        state["pending"] = {**pending, "id": order["confirmation_id"], "extra": True}
        await emit("preview", order)
        return f"Your total of ₹{pending['total']} exceeds ₹2,000. Reply yes again to confirm."
    state["order_id"] = order["order_id"]
    return f"Order {order['order_id']} placed. Ask me to track it anytime."


def describe(basket):
    items = ", ".join(f"{line['quantity']} × {line['name']}" for line in basket["lines"])
    return f"{basket['restaurant_name']} ({items})"


async def ask_craving(cart, state, history):
    """Ask one question. Offer the usual when it can be ordered right now."""
    if not cart["lines"] and history:
        usuals = (await history({})).get("usuals", [])
        if basket := next((b for b in usuals if not b["blockers"]), None):
            state["offered_usual"] = True
            return (
                f"Would you like your usual from {describe(basket)} for ₹{basket['total']}? "
                "Say “my usual”, or name a dish or cuisine."
            )
    return "What dish or cuisine are you in the mood for?"


async def reorder(s, rules, search, cart, state, call, emit, history):
    """Rebuild a past basket. Every line passes the same cart policy as a new order."""
    if cart["lines"]:
        return "Your cart already has items. Check out or remove them first, then say “my usual”."
    result = await history(rules) if history else {}
    if result.get("error"):
        return failure(result)
    usuals = result.get("usuals", [])
    if not usuals:
        return "I don’t have a past order to repeat yet. Which dish would you like?"
    if re.search(r"\bfrom\b", s):
        usuals = [
            b for b in usuals if re.search(rf"\b{re.escape(b['restaurant_name'].lower())}\b", s)
        ]
    elif query := search.get("query"):
        usuals = [b for b in usuals if any(query in d["name"].lower() for d in b["lines"])]
    if not usuals:
        return "I couldn’t find a past order like that. Which dish would you like?"
    basket = usuals[0]
    if basket["blockers"]:
        reason = basket["blockers"][0].lower().replace("_", " ")
        return (
            f"I can’t repeat your usual from {describe(basket)} because of: {reason}. "
            "Which dish would you like instead?"
        )
    for line in basket["lines"]:
        cart = await call(
            "add_to_cart",
            dish_id=line["dish_id"],
            quantity=line["quantity"],
            expected_revision=cart["revision"],
            constraints=rules,
        )
        if cart.get("error"):
            return failure(cart) + " Your usual may be incomplete, so check your cart."
    return await review(cart, state, call, emit)


def affirmative(text):
    return text.lower().strip().rstrip("।.! ") in {
        "yes",
        "yes please",
        "haan",
        "ha",
        "haan ji",
        "हाँ",
        "हां",
        "हाँ जी",
        "हां जी",
    }


async def respond(text: str, profile: dict, state: dict, call, emit, history=None) -> str:
    s = normalize(text).rstrip("? ")
    suggestion = state.pop("suggestion", None)
    pending = state.pop("pending", None)
    offered = state.pop("offered_usual", False)
    state.pop("usage", None)
    state.pop("planner", None)
    if re.search(r"[ऀ-ॿ]", s):
        return "Please repeat the dish and restrictions in English or Roman Hinglish."
    if "?" in text and s in {"yes", "yes please", "haan", "haan ji", "ha"}:
        return "No order placed. Say “review cart” to check the total before confirming."
    if affirmative(text) and offered and not pending:
        # Accepting an offer only builds a preview. Placing it needs a separate approval.
        s = "my usual"
    elif affirmative(text):
        return await approve(pending, state, call, emit)
    if s in {"no", "no thanks", "cancel", "stop", "nahi", "nahin", "never mind"}:
        return "No order placed. Your cart is unchanged."
    if s in {
        "track",
        "track order",
        "track my order",
        "status",
        "cancel order",
        "cancel my order",
        "where is my order",
    }:
        if "order_id" not in state:
            return "Which order would you like to check?"
        result = await call(
            "cancel_order" if s.startswith("cancel") else "track_order", order_id=state["order_id"]
        )
        return (
            failure(result)
            if result.get("error")
            else f"Order {result['order_id']} · {result['status']}"
        )
    try:
        rules, search = parse(s)
    except ValueError as exc:
        return str(exc)
    inferred = False
    if (
        not search
        and not rules
        and not pending
        and not suggestion
        and not re.search(
            r"\b(yes|haan|cart|usual|reorder|preview|checkout|make|add|remove|delete|swap|replace|from|nice|anything|confirm)\b",
            s,
        )
    ):
        action = await plan(s, state, DISHES + [c.lower() for c in CUISINES])
        if action:
            name, args = action
            if name == "clarify":
                return "Which dish or cuisine would you like?"
            if name == "view_cart":
                view = await call(name)
                if view.get("error"):
                    return failure(view)
                if not view["lines"]:
                    return "Your cart is empty."
                items = ", ".join(f"{line['quantity']} × {line['name']}" for line in view["lines"])
                return f"{items} · ₹{view['total']}. Say “review cart” to check out."
            search = args
            inferred = True
    cart = await call("view_cart")
    if cart.get("error"):
        return failure(cart)
    lines = cart["lines"]
    if s in {
        "preview",
        "preview order",
        "view cart",
        "cart",
        "show my cart",
        "checkout",
        "place order",
        "review cart",
        "review",
    }:
        return await review(cart, state, call, emit)

    async def change(**args):
        updated = await call(
            "add_to_cart", expected_revision=cart["revision"], constraints=rules, **args
        )
        return await review(updated, state, call, emit)

    if s in {"add it", "order it", "add that"}:
        if not suggestion or suggestion["revision"] != cart["revision"]:
            return "Which item should I add?"
        rules = suggestion["rules"]
        return await change(dish_id=suggestion["id"], quantity=suggestion["count"])
    if re.search(r"\b(?:usual|reorder)\b", s):
        return await reorder(s, rules, search, cart, state, call, emit, history)
    if re.search(r"(?<!\w)[−-]\s*\d|\d+[./]\d+", s):
        return "How many whole portions would you like?"
    count = quantity(s)
    if count is not None and not 1 <= count <= 100:
        return "How many portions would you like, between 1 and 100?"
    swapping = bool(re.search(r"\b(swap|replace|less spicy|milder)\b", s))
    editing = bool(re.search(r"\b(make it|make that|remove|delete|do kar do)\b", s))
    old = None
    if swapping or editing:
        candidates = lines
        source = re.split(r"\b(?:for|with)\b", s)[0]
        try:
            _, original = parse(source)
        except ValueError as exc:
            return str(exc)
        if "query" in original:
            candidates = [line for line in lines if original["query"] in line["name"].lower()]
        if len(candidates) != 1:
            return "Which item should I change?"
        old = candidates[0]
        if not swapping:
            removing = "remove" in s or "delete" in s
            if not removing and not count:
                return "How many portions should I set?"
            if removing and count and count < old["quantity"]:
                removing, count = False, old["quantity"] - count
            return await change(
                operation="remove" if removing else "set",
                dish_id=old["dish_id"],
                quantity=count or 1,
            )
        count = old["quantity"]
        if "less spicy" in s or "milder" in s:
            if old["spice_level"] <= 1:
                return (
                    "That item is already at the lowest spice level. Would you like another dish?"
                )
            search = {"max_spice": old["spice_level"] - 1}
        else:
            target = re.split(r"\b(?:for|with)\b", s)[-1]
            _, search = parse(target)
            if target == s or not search:
                return "What should I swap it for?"
    count = count or 1
    named = re.search(r"\bfrom ([^,]+)", s)
    if re.fullmatch(r"(?:something )?(?:nice|good|anything|surprise me)", s):
        return await ask_craving(cart, state, history)
    if not (search or rules or named):
        if not os.getenv("TWIGGY_MODEL_URL") and (hint := await model_hint(s, state)):
            _, search = parse(hint)
        if not search:
            return await ask_craving(cart, state, history)
    cap = min(profile["budget"], rules.get("max_total", profile["budget"]))
    remaining = cap - cart["total"] + (old["price"] * count if old else 0)
    if remaining < count:
        return "That exceeds your budget. Would you like to adjust the cart?"
    for k in ("diet", "exclude_allergens", "max_eta_minutes"):
        if k in rules:
            search[k] = rules[k]
    result = await call("search_restaurants", max_price=int(remaining // count), **search)
    if result.get("error"):
        return failure(result)
    options = []
    for restaurant in result["restaurants"]:
        if named and named[1].strip() != restaurant["name"].lower():
            continue
        if lines and restaurant["restaurant_id"] != cart["restaurant_id"]:
            continue
        for dish in restaurant["dishes"]:
            if old and dish["dish_id"] == old["dish_id"]:
                continue
            if search.get("query", "") not in dish["name"].lower():
                continue
            options.append(dish)
    if not options:
        if inferred:
            return "I couldn’t verify a suitable match. Which dish or cuisine did you mean?"
        if named:
            return "I couldn’t verify that restaurant with your filters. Which restaurant did you mean?"
        # Offer a different meal only with explicit opt-in. Keep all hard filters.
        if not lines and (search.get("query") or search.get("cuisine")):
            flexible = {k: v for k, v in search.items() if k not in ("query", "cuisine")}
            other = await call("search_restaurants", max_price=int(remaining // count), **flexible)
            choices = [
                d for r in other.get("restaurants", []) for d in r["dishes"] if "dish_id" in d
            ]
            if choices:
                words = set(search.get("query", "").lower().split())
                alternative = min(
                    choices,
                    key=lambda d: (
                        -len(words.intersection(d["name"].lower().split())),
                        -d["rating"],
                        d["price"],
                    ),
                )
                state["suggestion"] = {
                    "id": alternative["dish_id"],
                    "count": count,
                    "rules": rules,
                    "revision": cart["revision"],
                }
                return (
                    f"I couldn’t find that in {profile['city']} within your limits. "
                    f"Would you like {count} × {alternative['name']} for ₹{count * alternative['price']} instead? "
                    "Say “add it” to see a preview."
                )
        if count > 1 and not lines:
            single = await call("search_restaurants", max_price=remaining, **search)
            if any(
                search.get("query", "") in dish["name"].lower()
                for restaurant in single.get("restaurants", [])
                for dish in restaurant["dishes"]
            ):
                return (
                    f"I couldn’t fit {count} portions within ₹{cap}. Would you like fewer portions?"
                )
            return f"I couldn’t find even one matching portion in {profile['city']} within ₹{cap} and your filters. Would you like a different dish?"
        return "I couldn’t find a match within your diet, allergy, budget and delivery limits. Would you like a different dish?"
    chosen = min(
        options, key=lambda d: (-d.get("rating", 0), d["eta_minutes"], d["price"], d["dish_id"])
    )
    if (
        inferred
        or "allergic" in s
        or re.search(r"\b(show|find|suggest|recommend|browse|options)\b", s)
    ):
        state["suggestion"] = {
            "id": chosen["dish_id"],
            "rules": rules,
            "count": count,
            "revision": cart["revision"],
        }
        return f"One option matching your filters is {chosen['name']} at ₹{chosen['price']} · {chosen['eta_minutes']} min. Say “add it” to review your cart."
    return await change(
        dish_id=chosen["dish_id"],
        quantity=count,
        **({"operation": "swap", "replace_dish_id": old["dish_id"]} if old else {}),
    )
