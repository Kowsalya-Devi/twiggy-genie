"""Genie's web endpoints. Live updates use SSE (Server-Sent Events): one long reply made of small messages."""
import asyncio
import json
import traceback
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agent.genie import run_turn
from app.auth import bearer, current_user
from app.db import SessionLocal, get_db
from app.models import Conversation, User
from app.services import orders, suggest

router = APIRouter(prefix="/api", tags=["genie"])
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}   # tell proxies not to hold messages back
_running: set[asyncio.Task] = set()      # keeps running turns from being garbage-collected


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


def sse(event: dict) -> str:
    """One SSE message: 'data: {...}' followed by an empty line."""
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


@router.post("/chat")
async def chat(
    body: ChatIn, user: User = Depends(current_user), creds: HTTPAuthorizationCredentials = Depends(bearer),
):
    """Send Genie a message. The reply streams back as events: text, tool_start, tool_end, cart, order, done."""
    queue: asyncio.Queue[dict | None] = asyncio.Queue()

    async def work():
        try:
            await run_turn(user.id, creds.credentials, body.message, queue.put)
        except Exception:                 # never leave the browser waiting forever
            traceback.print_exc()
            await queue.put({"type": "error", "text": "Something went wrong. Please try again."})
        finally:
            await queue.put(None)         # None means "finished"

    async def events() -> AsyncIterator[str]:
        while (event := await queue.get()) is not None:
            yield sse(event)

    # The turn runs as its own task, so it finishes and is saved even if the browser disconnects.
    task = asyncio.create_task(work())
    _running.add(task)
    task.add_done_callback(_running.discard)
    return StreamingResponse(events(), media_type="text/event-stream", headers=SSE_HEADERS)


@router.get("/chat")
def chat_history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Earlier messages, so the chat is still there after a page reload."""
    row = db.get(Conversation, user.id)
    return {"messages": row.messages if row else [], "awaiting_confirmation": bool(row and row.pending)}


@router.delete("/chat")
def reset_chat(user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.get(Conversation, user.id)
    if row:
        db.delete(row)
        db.commit()
    return {"messages": [], "awaiting_confirmation": False}


@router.get("/suggestions")
def get_suggestions(user: User = Depends(current_user)):
    """Ideas for the empty chat, based on time of day and weather."""
    return suggest.suggestions(user.city)


@router.get("/orders/{order_id}/stream")
async def stream_order(order_id: int, user: User = Depends(current_user)):
    """Push an order's status to the browser whenever it changes (G3)."""
    def read_order() -> dict:
        with SessionLocal() as db:
            return orders.track(db, user, order_id).model_dump(mode="json")

    first = await run_in_threadpool(read_order)      # a wrong id gives a normal 404 before streaming starts

    async def events() -> AsyncIterator[str]:
        order, last_status = first, None
        while True:
            if order["status"] != last_status:
                last_status = order["status"]
                yield sse({"type": "order", "order": order})
            else:
                yield ": still here\n\n"              # an SSE comment; keeps the connection open
            if last_status in {"DELIVERED", "CANCELLED"}:
                return
            await asyncio.sleep(2)
            order = await run_in_threadpool(read_order)

    return StreamingResponse(events(), media_type="text/event-stream", headers=SSE_HEADERS)
