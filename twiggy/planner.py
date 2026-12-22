"""Optional local model. Only validated read operations can cross this boundary."""

import json
import os
from copy import deepcopy

import httpx
from pydantic import BaseModel, ConfigDict, Field


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str = Field(min_length=1, max_length=60)


def tool(name, description, schema):
    return {
        "type": "function",
        "function": {"name": name, "description": description, "parameters": schema},
    }


empty = {"type": "object", "properties": {}, "additionalProperties": False}
TOOLS = [
    tool(
        "search_restaurants",
        "Find a specific dish or cuisine using its common Indian menu name.",
        Search.model_json_schema(),
    ),
    tool("view_cart", "Show the contents of the current basket.", empty),
    tool("clarify", "Ask for more information when intent or safety is unclear.", empty),
]


def validate(choice, foods):
    name = choice["name"]
    args = json.loads(choice["arguments"])
    if name == "search_restaurants":
        query = Search.model_validate(args).query.strip().casefold()
        if query in foods:
            return name, {"query": query}
    if name in {"view_cart", "clarify"} and args == {}:
        return name, {}
    raise ValueError("Unsupported model request")


# Restrict ambiguous language to curated, supported catalogue concepts.
GLOSSARY = {
    "crepe": ["dosa", "masala dosa", "mysore masala dosa"],
    "steamed cake": ["idli"],
    "rice cake": ["idli"],
    "cottage cheese": ["paneer", "chilli paneer", "kadai paneer", "paneer butter masala"],
    "flatbread": ["paratha"],
    "chickpea": ["chole bhature"],
    "lentil": ["dal makhani", "vada", "idli"],
}


async def plan(text, state, foods):
    base = os.environ.get("TWIGGY_MODEL_URL")
    if not base:
        return None
    state["planner"] = "fallback"
    matches = {
        dish for phrase, terms in GLOSSARY.items() if phrase in text.casefold() for dish in terms
    }
    if matches:
        foods = [dish for dish in foods if dish in matches]
    tools = deepcopy(TOOLS)
    tools[0]["function"]["parameters"]["properties"]["query"]["enum"] = foods
    payload = {
        "model": "twiggy-local",
        "temperature": 0,
        "max_tokens": 100,
        "tools": tools,
        "parallel_tool_calls": False,
        "chat_template_kwargs": {"enable_thinking": False},
        "tool_choice": "required",
        "messages": [
            {
                "role": "system",
                "content": "Call exactly one tool. Map descriptions of Indian food to their nearest menu dish. For a basket inquiry use view_cart. For unclear requests use clarify. /no_think",
            },
            {"role": "user", "content": text},
        ],
    }
    try:
        async with httpx.AsyncClient(timeout=35, trust_env=False) as client:
            response = await client.post(base.rstrip("/") + "/chat/completions", json=payload)
            result = response.raise_for_status().json()
        state["usage"] = result.get("usage")
        calls = result["choices"][0]["message"]["tool_calls"]
        if len(calls) != 1:
            return None
        action = validate(calls[0]["function"], foods)
        state["planner"] = action[0]
        return action
    except (ValueError, TypeError, KeyError, IndexError, httpx.HTTPError):
        return None
