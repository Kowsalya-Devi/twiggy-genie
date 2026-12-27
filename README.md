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

## Test logins

- **Fastest:** open the [live app](https://twiggy-genie-auff.onrender.com) and click one of the three demo profiles. Each click creates a fresh user, so nobody shares your cart.
- **Email login:** `demo@example.com` / `twiggy-demo-2026` (vegetarian, peanut allergy, Bengaluru). This account is shared, so its cart may not be empty.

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

More detail, including the order flow and the data model, is in [ARCHITECTURE.md](ARCHITECTURE.md).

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

## Feature status

| | Feature | Status | Notes |
|---|---|---|---|
| M1 | Login and profile | ✅ Done | Address, diet, allergens and budget. Every cart and order belongs to one user. |
| M2 | Commerce API | ✅ Done | Search filters, menus, carts, order simulator. Closed restaurants cannot take orders. |
| M3 | MCP server | ✅ Done | All 8 required tools, plus `get_profile`, `get_usual` and `update_cart_item`. Tested with MCP Inspector. |
| M4 | Genie agent | ✅ Done | Multi-turn edits, one question when a request is unclear, preview, then waits for a yes. |
| M5 | Guardrails in code | ✅ Done | See [Safety is code, not prompt](#safety-is-code-not-prompt). |
| M6 | Evals | ✅ Done | All 40 sample intents and 16 trap cases. See [Results](#results). |
| G1 | Streaming and tool trace | ✅ Done | Each tool call is shown with its inputs and time. |
| G2 | Memory | ✅ Done | "My usual" is worked out from past orders. |
| G3 | Live tracking | ✅ Done | Status changes are pushed into the chat over SSE. |
| Bonus | Voice | ✅ Done | Speech in and out. Voice input works only in Chrome and Edge. |
| Bonus | Hinglish | ✅ Done | Genie replies in the language you use. |
| Bonus | Time and weather suggestions | ✅ Done | Based on your city. |
| Bonus | Group orders | ❌ Not built | Left out to finish testing the required features. |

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

The first start creates a SQLite database and loads the dataset. Settings are in [backend/.env.example](backend/.env.example):

| Setting | What it does |
|---|---|
| `GEMINI_API_KEY` | Needed for chat. The API and MCP server work without it. |
| `GEMINI_MODEL` | The main Gemini model |
| `DATABASE_URL` | SQLite by default; a Postgres address in production |
| `CONFIRMATION_TTL_SECONDS` | How long a confirmation id lasts (300 = 5 minutes) |
| `SIM_SPEEDUP` | How much faster than real life orders move (10 = ten times) |

```bash
python -m pytest              # 113 tests, no API key needed
python evals/run_evals.py     # 56 cases, about 5 minutes on the free Gemini tier (server must be running)
```

**Deploy:** create a free Postgres database on [Neon](https://neon.com), then on [Render](https://render.com) choose New > Blueprint, pick this repo, and paste `DATABASE_URL` and `GEMINI_API_KEY`.

## Tech stack

FastAPI, SQLAlchemy, Postgres, the official MCP Python SDK, Gemini 3.5 Flash-Lite, React, Vite and Tailwind CSS. Tested by GitHub Actions on SQLite, Postgres and Docker at every push.

## AI usage log

I built this with **Claude Code** (Anthropic's coding assistant). It wrote most of the code, tests and documentation, following my requirements and decisions. The app itself uses **Gemini** for chat.

| Date | What AI helped with | What I did |
|---|---|---|
| 21 Dec | Explained the problem, proposed a plan, wrote the database models and dataset loading | Chose Python, React, Gemini, Render and Neon; approved the plan; set up the repo |
| 23 Dec | Login, search, cart, orders, guardrails, the MCP server and the first 69 tests | Tried the API by hand and committed each part |
| 27 Dec | Genie agent, website, evals, Docker, CI and documentation | Tested the app and voice in the browser, chose what to keep or drop, set up Neon and Render, and deployed |

**Mistakes in the AI's work that testing caught:**

- "Haan do kar do" ("yes, make it two") was treated as a plain yes and could have placed the wrong order. The yes check was fixed and now has tests for it.
- Searching for "jain food" looked for the word "jain" in dish names instead of applying the diet.
- Voice input failed silently in Brave, so the microphone is now hidden there and the app says which browsers work.
- Some eval checks marked correct answers as failures, so the checks were fixed too.
