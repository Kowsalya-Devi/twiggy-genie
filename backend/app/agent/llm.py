"""Talks to Gemini: streaming, retries, a backup model, and token/cost counting."""
import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

import httpx
from google import genai
from google.genai import errors, types

from app.config import GEMINI_API_KEY, GEMINI_FALLBACK_MODEL, GEMINI_MODEL

# Paid-tier price in US dollars per 1 million tokens: (input, output). Source: ai.google.dev pricing, 27 Dec 2026.
# We run on the free tier, so this is what the same usage WOULD cost.
PRICES = {"gemini-3.5-flash-lite": (0.30, 2.50), "gemini-3.1-flash-lite": (0.25, 1.50)}
USD_TO_INR = 90      # rough rate, only used to show the cost in rupees

# What to try, in order: (model, seconds to wait first). The two models have separate rate limits,
# so switching at once beats waiting.
ATTEMPTS = [(GEMINI_MODEL, 0), (GEMINI_FALLBACK_MODEL, 0), (GEMINI_MODEL, 3), (GEMINI_FALLBACK_MODEL, 10)]


class LLMUnavailable(Exception):
    """Every attempt failed (Gemini overloaded, quota used up, or no API key)."""


@dataclass
class Usage:
    """Adds up what one chat turn used."""
    llm_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_inr: float = 0.0
    models: set[str] = field(default_factory=set)

    def add(self, model: str, meta: types.GenerateContentResponseUsageMetadata | None) -> None:
        self.llm_calls += 1
        self.models.add(model)
        if meta is None:
            return
        tokens_in = meta.prompt_token_count or 0
        tokens_out = (meta.candidates_token_count or 0) + (meta.thoughts_token_count or 0)
        price_in, price_out = PRICES.get(model, (0.30, 2.50))
        self.input_tokens += tokens_in
        self.output_tokens += tokens_out
        self.cost_inr += (tokens_in * price_in + tokens_out * price_out) / 1_000_000 * USD_TO_INR


_client: genai.Client | None = None


def get_client() -> genai.Client:
    """Create the Gemini client on first use, so the shop still works without an API key."""
    global _client
    if _client is None:
        if not GEMINI_API_KEY:
            raise LLMUnavailable("GEMINI_API_KEY is not set")
        _client = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(timeout=30_000))
    return _client


async def stream_reply(
    history: list[types.Content], system: str, tools: list[types.FunctionDeclaration], usage: Usage,
) -> AsyncIterator[str | types.Content]:
    """Ask Gemini for its next step. Yields text pieces as they arrive, then the complete reply."""
    config = types.GenerateContentConfig(
        system_instruction=system,
        tools=[types.Tool(function_declarations=tools)],
        temperature=0.2,     # low = consistent choices
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),   # we run tools ourselves
    )
    client = get_client()
    last_error: Exception | None = None
    for model, wait in ATTEMPTS:
        await asyncio.sleep(wait)
        parts: list[types.Part] = []
        meta = None
        showed_text = False
        try:
            async for chunk in await client.aio.models.generate_content_stream(
                model=model, contents=history, config=config,
            ):
                meta = chunk.usage_metadata or meta
                content = chunk.candidates[0].content if chunk.candidates else None
                for part in (content.parts if content and content.parts else []):
                    if part.text and not part.thought:
                        showed_text = True
                        yield part.text
                    parts.append(part)
        except (errors.APIError, httpx.HTTPError) as e:
            last_error = e
            if showed_text:      # the user already saw half an answer: do not start again
                break
            continue
        usage.add(model, meta)
        if any(p.text or p.function_call for p in parts):
            yield types.Content(role="model", parts=parts)
            return
        last_error = RuntimeError("Gemini sent an empty reply")
    raise LLMUnavailable(str(last_error)[:900])
