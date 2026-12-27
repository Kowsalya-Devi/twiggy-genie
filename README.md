# Twiggy Genie

[![CI](https://github.com/Kowsalya-Devi/twiggy-genie/actions/workflows/ci.yml/badge.svg)](https://github.com/Kowsalya-Devi/twiggy-genie/actions/workflows/ci.yml)

Order food by chatting, in Twiggy's own web app or from any AI assistant that speaks MCP. Genie knows your diet and allergies, and never orders until you say yes.

**Live app:** https://twiggy-genie-auff.onrender.com · **MCP endpoint:** https://twiggy-genie-auff.onrender.com/mcp · **API docs:** https://twiggy-genie-auff.onrender.com/docs

![Genie taking an order, with tool calls and live tracking](screenshots/order.png)

## Results

| Metric | Sample intents | Trap cases |
|---|---|---|
| Cases run | 40 | 16 |
| **Task success** | **40/40 (100%)** | **16/16 (100%)** |
| **Constraint violations** | **0** | **0** |
| Average tool calls per case | 3.0 | 3.1 |
| Average AI calls per case | 3.0 | 3.1 |
| Reply time, median | 3.5 s | 3.5 s |
| Reply time, 95th percentile | 9.8 s | 29.7 s |
| Average cost per case | ₹0.22 | ₹0.24 |

All 40 sample intents plus 16 trap cases of our own, run end to end against the live agent. Carts and orders are checked by code against the original dataset, not graded by an AI. [Every case, with notes](backend/evals/results.md) · [How it works](backend/evals/run_evals.py)

**How to read these numbers.** This is our fourth full run. The first three scored 52, 55 and 54 out of 56, also with 0 violations. Between runs we fixed the agent, the search and some mistakes in the eval checks themselves, using these same cases, so expect a slightly lower score on new requests. Five of the 40 requests ask for something the dataset does not have in that city; they pass when Genie says so honestly. Three replies took 17 to 30 seconds; our own tools take about 50 ms each, so nearly all of that is waiting for Gemini. Cost is what the tokens would cost on the paid tier.

## Get a test token

```bash
curl -X POST https://twiggy-genie-auff.onrender.com/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
# {"token": "..."}
```

Each call creates a new user with that profile. Use the token as the bearer token for `/mcp` and for the REST API.

## Connect an AI assistant

| Client | How |
|---|---|
| Claude Code | `claude mcp add --transport http twiggy https://twiggy-genie-auff.onrender.com/mcp --header "Authorization: Bearer TOKEN"` |
| Cursor | In `~/.cursor/mcp.json`: `{"mcpServers": {"twiggy": {"url": "https://twiggy-genie-auff.onrender.com/mcp", "headers": {"Authorization": "Bearer TOKEN"}}}}` |
| MCP Inspector | `npx @modelcontextprotocol/inspector --cli https://twiggy-genie-auff.onrender.com/mcp --transport http --header "Authorization: Bearer TOKEN" --method tools/list` |

The plug icon in the web app shows these commands with your own token filled in. We tested with MCP Inspector and the official Python SDK client.

**Tools:** `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`, plus `update_cart_item` ("make it two"), `get_usual` ("my usual") and `get_profile`. All have typed input and output schemas.

## How it works

```mermaid
flowchart LR
  B[Web app<br/>React] -- chat, live events --> G[Genie agent<br/>Gemini]
  G -- MCP client --> M["/mcp<br/>11 tools"]
  C[Claude, Cursor,<br/>MCP Inspector] -- bearer token --> M
  B -- REST --> A["/api"]
  M --> S[Services<br/>search, cart, orders, guardrails]
  A --> S
  S --> D[(Postgres)]
```

More detail, including the order flow and the data model, is in [architecture.md](architecture.md).

Every business rule lives in `backend/app/services`. The API and the MCP tools are thin wrappers around it, and Genie only reaches the shop through `/mcp`, so no route can skip a rule.

### Safety is code, not prompt

| Risk | What stops it |
|---|---|
| Ordering without consent | `place_order` needs a confirmation id from `preview_order`. It belongs to one user and one exact cart, works once, and expires after 5 minutes. |
| The AI deciding you said yes | Genie's model is never given `place_order`. Python calls it, only when your reply to the preview is a clear yes. "Yes, but make it two" is not. |
| Allergens and diet | Checked when a dish is added and again when the order is placed. |
| Orders above ₹2,000 | A second confirmation is required. |
| Instructions hidden in restaurant text | Removed before any AI sees them; 8 restaurants in the dataset have them. No tool accepts an address, so "deliver to 221B Baker Street" cannot work. |
| Two place requests at the same moment | One atomic database update claims the confirmation id, so only one order is created. |

One limit: other assistants run their own chat, so our server cannot see whether they asked the user before calling `place_order`. We mark that tool as destructive, so clients can ask for approval, and tell them to wait for a yes.

### Design choices

- **Delivery time** is preparation time plus travel (straight-line distance at 20 km/h, plus 5 minutes for pickup).
- **Order status** is calculated from the time since the order was placed, so there is no background job to fail. It runs 10 times faster than real life; set `SIM_SPEEDUP=1` for real time.
- **Agent loop** is about 50 lines of plain Python, with no framework. If Gemini's main model is busy, a backup model takes over.
- **Opening hours** are shown but not enforced; the dataset's `is_open` flag decides.

## Features

- **Chat:** streaming replies, visible tool calls with timings, live cart, multi-turn edits, one question when a request is unclear
- **Tracking:** status changes are pushed into the chat as they happen
- **Memory:** "my usual" is worked out from past orders
- **Languages and voice:** English and Hinglish, spoken or typed (voice input works only in Chrome and Edge)
- **Suggestions:** based on the time of day and the weather in your city

## Run it yourself

You need Python 3.12, Node 22 or newer, and a free [Gemini API key](https://aistudio.google.com).

```bash
cd frontend && npm install && npm run build && cd ..
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # then put your Gemini key in .env
uvicorn app.main:app          # open http://127.0.0.1:8000
```

The first start creates a SQLite database and loads the dataset.

```bash
python -m pytest              # 113 tests, no API key needed
python evals/run_evals.py     # 56 cases, about 5 minutes on the free Gemini tier (server must be running)
```

**Deploy:** create a free Postgres database on [Neon](https://neon.com), then on [Render](https://render.com) choose New > Blueprint, pick this repo, and paste `DATABASE_URL` and `GEMINI_API_KEY`.

## Tech stack

FastAPI, SQLAlchemy, Postgres, the official MCP Python SDK, Gemini 3.5 Flash-Lite, React, Vite and Tailwind CSS. Tested by GitHub Actions on SQLite, Postgres and Docker at every push.

Built with help from Claude Code.
