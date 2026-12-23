"""HTTP entry point and the streaming bridge to the authenticated MCP client."""

import asyncio
import json
import logging
import os
import time
import weakref
from collections import defaultdict, deque
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pydantic import Field
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

from . import auth, commerce, genie, groups, tools
from .auth import credential, identify
from .db import Session

SERVERLESS = bool(os.getenv("VERCEL"))
STATIC = Path(__file__).resolve().parents[1] / "static"


def advance():
    with Session.begin() as db:
        return commerce.tick(db)


async def simulator():
    """Tick every second while orders are in progress. Otherwise let the database sleep."""
    moving = False
    while True:
        seen = tools.Activity.version
        try:
            active = await run_in_threadpool(advance)
        except Exception:
            logging.getLogger(__name__).exception("Simulator tick failed")
            await asyncio.sleep(5)
            continue
        # The tick that delivers the last order leaves nothing active, yet still has news.
        if active or moving:
            tools.Activity.version += 1
            seen += 1
        moving = active
        while not active and tools.Activity.version == seen:
            await asyncio.sleep(1)
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(app):
    async with tools.manager.run():
        # Serverless instances are paused between requests. Reads advance orders there instead.
        task = None if SERVERLESS else asyncio.create_task(simulator())
        try:
            yield
        finally:
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)


app = FastAPI(lifespan=lifespan)
app.include_router(auth.router)
app.include_router(groups.router)
app.mount("/static", StaticFiles(directory=STATIC))


@app.get("/")
def index():
    # The session token lives in browser storage, so only our own script file may run.
    policy = "script-src 'self'; object-src 'none'; base-uri 'none'"
    return FileResponse(STATIC / "index.html", headers={"Content-Security-Policy": policy})


@app.get("/health")
def health():
    return {"ok": True}


limits = defaultdict(deque)


@app.middleware("http")
async def guard(request: Request, call_next):
    origin = request.headers.get("origin")
    # Compare hosts, not schemes. GitHub's TLS tunnel rewrites our origin to https://localhost:8000
    # while the app itself is reached over plain HTTP.
    if (
        origin
        and urlsplit(origin).netloc != request.url.netloc
        and origin != os.getenv("PUBLIC_ORIGIN")
    ):
        return JSONResponse({"detail": "Invalid origin"}, 403)
    if int(request.headers.get("content-length", "0")) > 65536:
        return JSONResponse({"detail": "Request too large"}, 413)
    path = request.url.path
    if path in ("/api/signup", "/api/login", "/api/eval/token", "/api/chat"):
        now = time.monotonic()
        recent = limits[(path, request.client.host)]
        while recent and recent[0] < now - 60:
            recent.popleft()
        if len(recent) >= (240 if path in ("/api/eval/token", "/api/chat") else 20):
            return JSONResponse({"detail": "Please retry later"}, 429)
        recent.append(now)
    if path.rstrip("/") == "/mcp":
        if not request.headers.get("authorization", "").lower().startswith("bearer "):
            return JSONResponse(
                {"detail": "Bearer required"}, 401, headers={"WWW-Authenticate": "Bearer"}
            )
        try:
            await run_in_threadpool(auth.profile, request)
        except HTTPException:
            return JSONResponse(
                {"detail": "Invalid token"}, 401, headers={"WWW-Authenticate": "Bearer"}
            )
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Cache-Control"] = "no-store"
    return response


class Transport:
    async def __call__(self, scope, receive, send):
        await tools.manager.handle_request(scope, receive, send)


app.router.routes.append(Route("/mcp", Transport(), methods=["GET", "POST", "DELETE"]))


def invoke(request, name, **args):
    res = tools.execute(credential(request), name, args)
    if "error" in res:
        return JSONResponse(
            {**res, "detail": res["message"]}, 404 if res["error"] == "NOT_FOUND" else 409
        )
    return res


@app.get("/api/restaurants")
def restaurants(request: Request, q: Annotated[tools.Filters, Query()]):
    return invoke(request, "search_restaurants", **q.model_dump(exclude_none=True))


@app.get("/api/restaurants/{restaurant_id}/menu")
def menu(request: Request, restaurant_id: str):
    return invoke(request, "get_menu", restaurant_id=restaurant_id)


@app.get("/api/cart")
def cart(request: Request):
    return invoke(request, "view_cart")


@app.post("/api/cart/items")
def edit(request: Request, body: tools.Edit):
    return invoke(request, "add_to_cart", **body.model_dump(exclude_none=True))


@app.post("/api/orders/preview")
def preview(request: Request, body: tools.Revision | None = None):
    return invoke(
        request, "preview_order", **(body or tools.Revision()).model_dump(exclude_none=True)
    )


@app.post("/api/orders")
def place(request: Request, body: tools.Place):
    return invoke(request, "place_order", **body.model_dump())


@app.get("/api/orders")
def orders(request: Request):
    return invoke(request, "list_orders")


@app.get("/api/orders/usual")
def usual(request: Request):
    return invoke(request, "usual_orders")


@app.get("/api/orders/events")
async def events(request: Request):
    version = tools.Activity.version
    first = await run_in_threadpool(orders, request)

    async def changes():
        result = first
        previous = None
        seen = version
        deadline = time.monotonic() + 240
        while True:
            if result != previous:
                yield "data: " + json.dumps(result) + "\n\n"
                previous = result
            else:
                yield ": keepalive\n\n"
            active = any(o["status"] not in ("DELIVERED", "CANCELLED") for o in result["orders"])
            # End idle or long serverless streams. The browser reconnects when it needs news.
            if SERVERLESS and (not active or time.monotonic() > deadline):
                return
            await asyncio.sleep(2)
            if seen == tools.Activity.version and not (SERVERLESS and active):
                continue
            seen = tools.Activity.version
            try:
                result = await run_in_threadpool(orders, request)
            except HTTPException:
                return

    return StreamingResponse(
        changes(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@app.get("/api/orders/{order_id}")
def track(request: Request, order_id: str):
    return invoke(request, "track_order", order_id=order_id)


@app.post("/api/orders/{order_id}/cancel")
def cancel(request: Request, order_id: str):
    return invoke(request, "cancel_order", order_id=order_id)


class Chat(auth.Strict):
    text: str = Field(min_length=1, max_length=2000)
    review_ref: str | None = Field(None, max_length=64)


locks = weakref.WeakValueDictionary()


def read_user(raw):
    with Session() as db:
        return identify(db, raw)


def save_state(raw, user, state):
    with Session.begin() as db:
        current = identify(db, raw, True)
        # Another instance may have finished a turn meanwhile. Never overwrite its state.
        if current.revision == user.revision and current.state == user.state:
            current.state = state


def review_ref(pending):
    return auth.digest(pending["id"]) if pending else None


async def conversation(raw, text, lock, queue, expected):
    async def emit(kind, data):
        if kind == "preview":
            data = {**data, "review_ref": auth.digest(data["confirmation_id"])}
        await queue.put({**{k: v for k, v in data.items() if k != "confirmation_id"}, "type": kind})

    try:
        async with lock:
            user = await run_in_threadpool(read_user, raw)
            state = dict(user.state)
            # Never let a queued turn consume a newer challenge than the one it arrived with.
            if genie.affirmative(text) and review_ref(state.get("pending")) != expected:
                await emit("error", {"message": "The review changed. Please preview again."})
                return
            # Speak MCP to our own endpoint, in process unless a network address is configured.
            url = os.getenv("MCP_INTERNAL_URL")
            transport = None if url else httpx.ASGITransport(app)
            url = url or "http://localhost/mcp"
            async with httpx.AsyncClient(
                headers={"Authorization": "Bearer " + raw},
                trust_env=False,
                timeout=20,
                transport=transport,
            ) as http:
                async with streamable_http_client(url, http_client=http) as (recv, send, _):
                    async with ClientSession(recv, send) as client:
                        await client.initialize()
                        calls = 0

                        async def call(name, **args):
                            nonlocal calls
                            calls += 1
                            if calls > commerce.USUAL_LINES + 2:
                                raise RuntimeError("Tool limit reached")
                            result = await client.call_tool(name, args)
                            if result.isError or result.structuredContent is None:
                                raise RuntimeError(f"Invalid tool result for {name}")
                            data = result.structuredContent
                            summary = (
                                data.get("message")
                                or data.get("status")
                                or (
                                    "₹" + str(data["total"])
                                    if "total" in data
                                    else f"{len(data.get('restaurants', []))} restaurants"
                                )
                            )
                            await emit("tool", {"name": name, "summary": summary})
                            return data

                        async def history(rules):
                            return await run_in_threadpool(
                                tools.execute, raw, "usual_orders", rules
                            )

                        answer = await genie.respond(text, user.profile, state, call, emit, history)
            if state.get("pending"):
                state["pending"]["session"] = auth.digest(raw)
            await run_in_threadpool(save_state, raw, user, state)
            for i in range(0, len(answer), 12):
                await emit("text", {"text": answer[i : i + 12]})
                await asyncio.sleep(0.012)
            await emit("done", {"usage": state.get("usage"), "planner": state.get("planner")})
    except Exception:
        logging.getLogger(__name__).exception("Chat failed")
        await emit("error", {"message": "Please check your cart and order status before retrying."})
    finally:
        await queue.put(None)


@app.post("/api/chat")
async def chat(request: Request, body: Chat):
    raw = credential(request)
    user = await run_in_threadpool(read_user, raw)
    lock = locks.setdefault(user.id, asyncio.Lock())

    pending = user.state.get("pending")
    expected = review_ref(pending)
    if lock.locked():
        raise HTTPException(409, "A turn is still running. Wait for the reply.")
    if pending and genie.affirmative(body.text):
        # The web app always sends review_ref, empty when no review is on screen.
        # A duplicate first yes can arrive after issuance of the second challenge.
        require_ref = pending.get("extra") or body.review_ref is not None
        if pending.get("session") != auth.digest(raw) or (
            require_ref and body.review_ref != expected
        ):
            raise HTTPException(409, "Please review the current cart in this session first.")

    async def stream():
        queue = asyncio.Queue()
        task = asyncio.create_task(conversation(raw, body.text, lock, queue, expected))
        try:
            while (event := await queue.get()) is not None:
                yield json.dumps(event) + "\n"
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    return StreamingResponse(
        stream(), media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no"}
    )
