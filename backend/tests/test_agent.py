"""Genie's safety logic (M4, M5), tested without calling Gemini: free, fast and always the same."""
import asyncio

import pytest
from google.genai import types

from app.agent import genie
from app.agent.confirm import is_yes, speaks_hinglish


@pytest.mark.parametrize("message", [
    "yes", "Yes!", "ok", "yes please", "Yes, place the order", "go ahead", "confirm", "haan", "haan ji kar do", "theek hai", "हाँ",
])
def test_clear_yes(message):
    assert is_yes(message)


@pytest.mark.parametrize("message", [
    "no", "not now", "yes but make it two", "ok?", "is it spicy?", "don't place the order", "do not order", "yes and add a dosa",
    "", "thanks", "maybe", "cancel it", "yesterday's order", "nahi", "mat karo", "haan do kar do", "do kar do", "haan do",
])
def test_everything_else_is_not_a_yes(message):
    assert not is_yes(message)


def test_hinglish_detection():
    assert speaks_hinglish("bhai kuch teekha chahiye")
    assert not speaks_hinglish("something nice")


# ---------- The agent loop, with a scripted fake AI and a fake shop ----------

class FakeTools(genie.Tools):
    """Pretends to be our MCP server: remembers calls and returns prepared answers."""

    def __init__(self, answers):
        super().__init__(session=None, emit=self.record)
        self.answers, self.called, self.events = answers, [], []

    async def record(self, event):
        self.events.append(event)

    async def call(self, name, args):
        self.called.append((name, args))
        return self.answers[name]

    async def read(self, name):
        if name == "get_profile":
            return {"name": "", "city": "Pune", "diet": "veg", "allergens": [], "budget": 500}
        return CART

    async def declarations(self):
        return [types.FunctionDeclaration(name=n) for n in ("add_to_cart", "preview_order")]     # no place_order


CART = {"restaurant_name": "Dosa Point", "restaurant_id": "R035", "total": 200, "eta_minutes": 30, "item_count": 1,
        "items": [{"dish_id": "D1", "name": "Dosa", "quantity": 1, "price": 200, "line_total": 200, "spice_level": 2}]}
PREVIEW = {"confirmation_id": "cnf_1", "cart": CART, "delivery_address": "Home", "needs_high_value_confirmation": False}
ORDER = {"order_id": 7, "restaurant_name": "Dosa Point", "total": 200, "minutes_remaining": 3}


def fake_ai(monkeypatch, *steps):
    """Replace Gemini with fixed answers: each step is a text, or a list of tool names to call."""
    script = iter(steps)

    async def stream(history, system, tools, usage):
        step = next(script)
        if isinstance(step, str):
            yield step
            yield genie.said("model", step)
        else:
            calls = [types.Part(function_call=types.FunctionCall(name=n, args={})) for n in step]
            yield types.Content(role="model", parts=calls)
    monkeypatch.setattr(genie, "stream_reply", stream)


def ai_turn(tools):
    return asyncio.run(genie.ai_turn(tools, [genie.said("user", "hi")], False, genie.Usage(), tools.record))


def test_turn_stops_after_preview_and_waits(monkeypatch):
    tools = FakeTools({"add_to_cart": (True, CART), "preview_order": (True, PREVIEW)})
    fake_ai(monkeypatch, ["add_to_cart"], ["preview_order"], "THIS STEP MUST NEVER RUN")
    reply, pending = ai_turn(tools)
    assert "₹200" in reply and "NEVER RUN" not in reply
    assert pending["confirmation_id"] == "cnf_1"
    assert [name for name, _ in tools.called] == ["add_to_cart", "preview_order"]


def test_note_is_shown_but_not_sent_to_the_tool(monkeypatch):
    tools = FakeTools({"preview_order": (True, PREVIEW)})

    async def stream(history, system, declarations, usage):
        call = types.FunctionCall(name="preview_order", args={"note": "No thali in Pune, so I picked a dosa."})
        yield types.Content(role="model", parts=[types.Part(function_call=call)])
    monkeypatch.setattr(genie, "stream_reply", stream)
    reply, _ = ai_turn(tools)
    assert reply.startswith("No thali in Pune") and tools.called == [("preview_order", {})]


def test_ai_cannot_place_an_order_itself(monkeypatch):
    """Even if Gemini invents a place_order call, the code refuses to run it."""
    tools = FakeTools({})
    fake_ai(monkeypatch, ["place_order"], "Sorry, I can't do that.")
    ai_turn(tools)
    assert tools.called == []


def confirm(tools, **changes):
    return asyncio.run(genie.confirm_pending(tools, {**genie.pending_from(PREVIEW), **changes}, False))


def test_yes_places_the_previewed_order():
    tools = FakeTools({"place_order": (True, ORDER)})
    reply, pending = confirm(tools)
    assert "#7" in reply and pending is None
    assert tools.called == [("place_order", {"confirmation_id": "cnf_1", "confirm_high_value": False})]


def test_high_value_needs_two_yeses():
    tools = FakeTools({"place_order": (True, ORDER)})
    reply, pending = confirm(tools, total=2500, high_value=True)
    assert tools.called == [] and "₹2500" in reply                       # first yes: only asks again
    confirm(tools, **pending)
    assert tools.called[0][1]["confirm_high_value"] is True              # second yes: places it


def test_expired_preview_is_shown_again_not_ordered():
    tools = FakeTools({"place_order": (False, {"code": "CONFIRMATION_EXPIRED", "message": "expired"}),
                       "preview_order": (True, {**PREVIEW, "confirmation_id": "cnf_2"})})
    _, pending = confirm(tools)
    assert pending["confirmation_id"] == "cnf_2"
