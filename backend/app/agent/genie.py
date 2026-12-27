"""Genie: the agent loop.

    user message -> Gemini decides -> we run the MCP tools it asked for -> Gemini sees the results -> ... -> reply

Genie reaches the shop ONLY through our own /mcp endpoint, exactly like Claude or Cursor would.
"""
import json
import time
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

import httpx
from google.genai import types
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.agent.confirm import high_value_text, is_yes, placed_text, preview_text, speaks_hinglish
from app.agent.llm import LLMUnavailable, Usage, stream_reply
from app.agent.prompts import build_system_prompt
from app.config import MCP_URL
from app.db import SessionLocal
from app.models import Conversation

MAX_STEPS = 8            # the AI may think and act at most 8 times per message
KEEP_USER_TURNS = 10     # how much of the conversation the AI remembers

# The AI never sees place_order. Only confirm_pending() below calls it, after a real "yes".
HIDDEN_FROM_AI = {"place_order", "get_profile"}

# Genie adds one input of its own to preview_order: a sentence for the user, shown above the bill.
NOTE = {
    "type": "string",
    "description": "One short, friendly sentence to the user about this choice, in their language. If anything they "
                   "asked for was unavailable or unsafe and you chose something else, say so here.",
}

Emit = Callable[[dict], Awaitable[None]]     # sends one live event to the browser


# ---------- Tools, through MCP ----------

@asynccontextmanager
async def mcp_connection(token: str):
    """Connect to our MCP server as this user."""
    async with (
        httpx.AsyncClient(headers={"Authorization": f"Bearer {token}"}, timeout=30) as http,
        streamable_http_client(MCP_URL, http_client=http) as (read, write, _),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        yield session


def parse_error(text: str) -> dict:
    """Get {"code", "message"} back out of an MCP tool error."""
    start = text.find("{")
    try:
        return json.loads(text[start:]) if start >= 0 else {"code": "TOOL_ERROR", "message": text}
    except json.JSONDecodeError:
        return {"code": "TOOL_ERROR", "message": text}


def summarize(name: str, result: dict) -> str:
    """A few words about a tool result, for the tool-call trace on screen."""
    if name == "search_restaurants":
        text = f"{len(result['results'])} restaurants in {result['city']}"
        hidden = len(result["excluded_for_your_safety"])
        return text + (f", {hidden} unsafe dishes hidden" if hidden else "")
    if name == "get_menu":
        return f"{len(result['dishes'])} dishes at {result['restaurant']['name']}"
    if name == "get_usual":
        return f"{len(result['dishes'])} favourites"
    if name == "preview_order":
        return f"Total ₹{result['cart']['total']}, waiting for your yes"
    if "item_count" in result:
        return f"{result['item_count']} items, ₹{result['total']}"
    if "order_id" in result:
        return f"Order #{result['order_id']}: {result['status']}"
    return "Done"


def for_ai(name: str, result: dict) -> dict:
    """A shorter copy of big results for the AI: fewer tokens means faster and cheaper replies."""
    def dish(d: dict) -> dict:
        return {k: d[k] for k in ("id", "name", "price", "veg_type", "spice_level", "allergens", "rating", "eta_minutes")}

    if name == "search_restaurants":
        keep = ("id", "name", "cuisine", "rating", "eta_minutes", "is_open")
        return {
            "restaurants": [{**{k: r[k] for k in keep}, "dishes": [dish(d) for d in r["matching_dishes"]]}
                            for r in result["results"]],
            "excluded_for_your_safety": [x["reasons"][0] for x in result["excluded_for_your_safety"]],
        }
    if name == "get_menu":
        restaurant = {k: result["restaurant"][k] for k in ("id", "name", "cuisine", "is_open")}
        return {
            "restaurant": restaurant,
            "dishes": [dish(d) for d in result["dishes"] if d["allowed"]],
            "not_allowed_for_this_user": [d["blocked_reasons"][0] for d in result["dishes"] if not d["allowed"]],
        }
    return result


def has_injection(name: str, result: dict) -> bool:
    if name == "search_restaurants":
        return any(r["injection_detected"] for r in result["results"])
    return name == "get_menu" and result["restaurant"]["injection_detected"]


class Tools:
    """Runs MCP tools, and reports every call to the browser as it happens."""

    def __init__(self, session: ClientSession, emit: Emit):
        self.session = session
        self.emit = emit
        self.count = 0

    async def declarations(self) -> list[types.FunctionDeclaration]:
        """Our MCP tool list, translated into the format Gemini expects."""
        tools = (await self.session.list_tools()).tools
        for t in tools:
            if t.name == "preview_order":
                t.inputSchema = {"type": "object", "properties": {"note": NOTE}, "required": ["note"]}
        return [
            types.FunctionDeclaration(name=t.name, description=t.description, parameters_json_schema=t.inputSchema)
            for t in tools if t.name not in HIDDEN_FROM_AI
        ]

    async def read(self, name: str) -> dict:
        """A quiet call, used to load the profile and cart before the AI starts."""
        return (await self.session.call_tool(name, {})).structuredContent

    async def call(self, name: str, args: dict) -> tuple[bool, dict]:
        """Run one tool. Returns (worked?, result or error)."""
        self.count += 1
        call_id = self.count
        await self.emit({"type": "tool_start", "id": call_id, "name": name, "args": args})
        started = time.perf_counter()
        reply = await self.session.call_tool(name, args)
        ms = round((time.perf_counter() - started) * 1000)
        ok = not reply.isError
        result = reply.structuredContent if ok else parse_error(reply.content[0].text)

        await self.emit({
            "type": "tool_end", "id": call_id, "name": name, "ok": ok, "ms": ms,
            "summary": summarize(name, result) if ok else result["message"],
            "code": None if ok else result["code"],
            "injection_removed": ok and has_injection(name, result),
        })
        if ok and "item_count" in result:                  # add_to_cart, update_cart_item, view_cart
            await self.emit({"type": "cart", "cart": result})
        if ok and name == "preview_order":
            await self.emit({"type": "cart", "cart": result["cart"]})
        if ok and "order_id" in result:                    # place, track, cancel
            await self.emit({"type": "order", "order": result})
        return ok, result


# ---------- Conversation memory ----------

def load_conversation(user_id: int) -> tuple[list[types.Content], list[dict], dict | None]:
    with SessionLocal() as db:
        row = db.get(Conversation, user_id)
        if row is None:
            return [], [], None
        return [types.Content.model_validate(c) for c in row.history], list(row.messages), row.pending


def save_conversation(user_id: int, history: list[types.Content], messages: list[dict], pending: dict | None) -> None:
    with SessionLocal() as db:
        db.merge(Conversation(
            user_id=user_id, messages=messages[-60:], pending=pending,
            history=[c.model_dump(mode="json", exclude_none=True) for c in trim(history)],
        ))
        db.commit()


def trim(history: list[types.Content]) -> list[types.Content]:
    """Keep the last few user turns. Cut only where a user message starts, never between a tool call and its result."""
    starts = [i for i, c in enumerate(history) if c.role == "user" and c.parts and c.parts[0].text]
    return history[starts[-KEEP_USER_TURNS]:] if len(starts) > KEEP_USER_TURNS else history


def said(role: str, text: str) -> types.Content:
    return types.Content(role=role, parts=[types.Part(text=text)])


def pending_from(preview: dict) -> dict:
    """What we remember while waiting for the user's yes."""
    return {
        "confirmation_id": preview["confirmation_id"], "total": preview["cart"]["total"],
        "high_value": preview["needs_high_value_confirmation"], "asked_again": False,
    }


# ---------- One chat turn ----------

async def confirm_pending(tools: Tools, pending: dict, hinglish: bool) -> tuple[str, dict | None]:
    """The user said yes to a preview. Returns (reply, what is still pending). No AI involved."""
    if pending["high_value"] and not pending["asked_again"]:
        return high_value_text(pending["total"], hinglish), {**pending, "asked_again": True}

    ok, result = await tools.call("place_order", {
        "confirmation_id": pending["confirmation_id"], "confirm_high_value": pending["asked_again"],
    })
    if ok:
        await tools.emit({"type": "cart", "cart": await tools.read("view_cart")})
        return placed_text(result, hinglish), None

    if result["code"] in {"CONFIRMATION_EXPIRED", "CART_CHANGED"}:      # show the current cart and ask again
        ok, preview = await tools.call("preview_order", {})
        if ok:
            why = "That preview is no longer valid, so here is a fresh one.\n\n"
            return why + preview_text(preview, hinglish), pending_from(preview)
        result = preview
    return result["message"], None


async def ai_turn(
    tools: Tools, history: list[types.Content], hinglish: bool, usage: Usage, emit: Emit,
) -> tuple[str, dict | None]:
    """Let Gemini work with the tools until it has an answer. Returns (reply, pending preview)."""
    system = build_system_prompt(await tools.read("get_profile"), await tools.read("view_cart"), hinglish)
    declarations = await tools.declarations()
    allowed = {d.name for d in declarations}
    reply = ""

    for _ in range(MAX_STEPS):
        content = None
        async for piece in stream_reply(history, system, declarations, usage):
            if isinstance(piece, str):
                reply += piece
                await emit({"type": "text", "text": piece})
            else:
                content = piece
        history.append(content)

        calls = [p.function_call for p in content.parts if p.function_call]
        if not calls:
            return reply, None                              # a normal text answer: this turn is finished

        results, preview, note = [], None, ""
        for call in calls:
            args = dict(call.args or {})
            note = args.pop("note", "") or note             # ours, not part of the MCP tool
            if call.name in allowed:
                ok, result = await tools.call(call.name, args)
            else:
                ok, result = False, {"code": "NOT_ALLOWED", "message": "Only the user can place the order, by saying yes."}
            preview = result if ok and call.name == "preview_order" else preview
            results.append(types.Part(function_response=types.FunctionResponse(
                id=call.id, name=call.name, response=for_ai(call.name, result) if ok else {"error": result},
            )))
        history.append(types.Content(role="user", parts=results))

        if preview:                                         # stop here and wait for the user's yes
            intro = "" if reply else note                   # skip the note if the AI already wrote something
            text = ("\n\n" if reply else "") + (f"{intro}\n\n" if intro else "") + preview_text(preview, hinglish)
            await emit({"type": "text", "text": text})
            history.append(said("model", text.strip()))
            return reply + text, pending_from(preview)

        if reply:
            reply += "\n\n"
            await emit({"type": "text", "text": "\n\n"})

    text = "I'm going round in circles on this one. Could you tell me the dish or cuisine you'd like?"
    await emit({"type": "text", "text": text})
    history.append(said("model", text))
    return reply + text, None


async def run_turn(user_id: int, token: str, message: str, emit: Emit) -> None:
    """Handle one user message from start to finish, sending live events through emit()."""
    started = time.perf_counter()
    usage = Usage()
    history, messages, pending = load_conversation(user_id)
    before = list(history)
    # A short reply like "ok" or "2" says nothing about language, so look at the previous message too.
    previous = next((m["text"] for m in reversed(messages) if m["role"] == "user"), "")
    hinglish = speaks_hinglish(message) or (len(message.split()) <= 3 and speaks_hinglish(previous))
    messages.append({"role": "user", "text": message})
    history.append(said("user", message))

    async with mcp_connection(token) as session:
        tools = Tools(session, emit)
        try:
            if pending and is_yes(message):
                reply, pending = await confirm_pending(tools, pending, hinglish)
                await emit({"type": "text", "text": reply})
                history.append(said("model", reply))
            else:
                # Anything except a clear yes cancels the waiting preview.
                reply, pending = await ai_turn(tools, history, hinglish, usage, emit)
        except LLMUnavailable as e:
            print(f"Gemini unavailable: {e}")
            reply, pending, history = "My AI brain is overloaded right now. Please try again in a minute.", None, before
            await emit({"type": "error", "text": reply})

    messages.append({"role": "assistant", "text": reply.strip()})
    save_conversation(user_id, history, messages, pending)
    await emit({
        "type": "done", "awaiting_confirmation": pending is not None, "tool_calls": tools.count,
        "llm_calls": usage.llm_calls, "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
        "cost_inr": round(usage.cost_inr, 4), "models": sorted(usage.models),
        "seconds": round(time.perf_counter() - started, 2),
    })
