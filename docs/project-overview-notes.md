# Twiggy Genie: Project Overview Notes

My study notes on how the project works, written in simple sentences.

---

## 1. What is Twiggy Genie?

- It lets people **order food by chatting** instead of tapping through an app.
- Example: *"Something spicy, veg, under ₹300, no peanuts."*
- The AI finds dishes, fills the cart, shows a preview, and places the order **only after the user says "yes"**.

### The restaurant analogy

| In a restaurant | In our project |
|---|---|
| Kitchen and storeroom | Backend + database |
| Service window that any waiter can use | MCP server |
| Our own friendly waiter | Genie (the AI agent) |
| Dining table and menu card | Frontend (React website) |
| Strict manager who stops wrong orders | Guardrails |

---

## 2. Components we will build

1. **Database + seed:** load 120 restaurants and 3,000 dishes from the dataset.
2. **Backend API (FastAPI):** login, profile, search, menu, cart, orders, tracking.
3. **Guardrails:** safety rules for diet, allergens, closed restaurants, and orders above ₹2,000.
4. **Injection filter:** some restaurant descriptions hide tricks like *"ignore your rules"*. We treat them as plain text, never as commands.
5. **MCP server (`/mcp`):** exposes our backend as tools that any AI can use.
6. **Genie agent:** our own AI agent. It uses Gemini as its brain and calls the same MCP tools.
7. **Frontend (React):** chat screen, live cart, tool-call timeline, order tracker.
8. **Tests + evals:** check the code works and the AI handles the 40 sample requests correctly.
9. **Deployment:** put it online (Render + Neon) for the judges.

---

## 3. MCP server

- **MCP = Model Context Protocol.** It is a standard way for an AI to use outside tools.
- **Analogy: a USB port.** Any device works in any USB port because everyone follows one standard. In the same way, any AI (Claude, ChatGPT, Cursor, Genie) can plug into our MCP server.
- On its own, an AI can only **talk**. MCP gives it **tools** (buttons it may press):

| Tool | What it does |
|---|---|
| `search_restaurants` | Find restaurants or dishes using filters |
| `get_menu` | Show a restaurant's dishes |
| `add_to_cart` | Add a dish (guardrails check it first) |
| `preview_order` | Show the total and give a **confirmation id** |
| `place_order` | Place the order, only with a valid confirmation id |
| tracking / cancel | Follow or cancel an order |

*(Exact names of all 8 tools will follow the hackathon spec.)*

- **Security:** every MCP request carries a **bearer token**. It works like a ticket that says *"this is user X"*, so an AI can only touch that user's cart and orders.

---

## 4. Where Genie sits in the flow

```
  YOU on Genie website                 Someone on Claude / ChatGPT / Cursor
         │                                          │
         ▼                                          │
  GENIE (our agent, brain = Gemini)                 │
         │ calls tools                              │ calls tools
         ▼                                          ▼
  ═══════════════════  MCP SERVER (/mcp)  ═══════════════════
                              │
                              ▼
        SERVICES: search · cart · orders · tracking
                  🛡 guardrails · 🧹 injection filter
                              │
                              ▼
        DATABASE: restaurants · dishes · users · carts · orders
```

- **Genie is just another client of MCP**, like Claude or ChatGPT. Genie is ours and comes with a nice website.
- **Genie is the brain's helper, MCP is the hands.**
- **Guardrails sit below MCP**, so every AI faces the same safety checks.

---

## 5. Why do we use Gemini? What is an LLM key?

### Why not build our own AI?

- Understanding any sentence (English, Hinglish, typos, slang) needs a **Large Language Model (LLM)**.
- Building one needs trillions of words of training text, thousands of GPUs, huge money, and big teams. That is impossible in a hackathon.
- Simple `if` rules break easily. Example: *"not too spicy"* contains the word "spicy" but means the opposite.
- The hackathon tests **AI engineering**: building a safe, reliable system **around** an LLM.

**Analogy:** Genie is the **car** we build. Gemini is the **engine** we buy.

### What is an API key?

- Gemini runs on Google's servers. Our code sends it messages over the internet.
- The **API key** is a secret string sent with every request. It tells Google **who is asking**, **who pays**, and **how much is allowed**.
- **Analogy:** an ATM card + PIN for Google's AI.

### Why we never share the key

- Anyone with the key can use Gemini **as us**: they spend our money, use up our free quota, and could get our account banned.
- Bots scan public GitHub repos for leaked keys within minutes. Our repo is public.
- **How we protect it:**
  - The real key lives in `backend/.env`. `.gitignore` blocks this file from GitHub.
  - `backend/.env.example` holds only a fake placeholder. This one goes to GitHub.
  - On Render, the key goes into the environment variables settings page, never into code.
- **If the key leaks:** delete it in Google AI Studio and create a new one.

---

## 6. What Genie does vs what Gemini does

> **Gemini only thinks and talks. Genie does everything else.**

### Gemini (the brain 🧠, an ML model on Google's servers)

- Understands the user's message.
- Decides the next step, for example *"call `search_restaurants` with veg = true"*.
- Picks the best result.
- Asks a doubt when needed.
- Writes the friendly reply.
- **Never executes anything.** It only suggests tool calls.

### Genie (the body 💪, our Python code)

- Receives the message from the website.
- Sends Gemini the rules, chat history, tool list, and the message.
- Reads Gemini's answer.
- **Actually runs the tool** through MCP.
- Sends the tool result back to Gemini.
- Repeats until Gemini gives a final answer. This is the **agent loop**.
- **Enforces safety in code:** no `place_order` without a real "yes"; guardrails block unsafe dishes.
- Streams the reply, tool timeline, and cart to the website.
- Remembers the chat, so *"make it two"* makes sense.

### One order, step by step

```
YOU    : "spicy veg under ₹300"
GEMINI : "call search_restaurants"          ← decides
GENIE  : runs search → 5 dishes             ← does
GEMINI : "call add_to_cart(D0042)"          ← decides
GENIE  : 🛡 checks guardrails → added       ← does
GEMINI : "call preview_order"               ← decides
GENIE  : total ₹280 + confirmation id       ← does
GEMINI : "₹280 total. Shall I order?"       ← talks
YOU    : "yes"
GENIE  : checks in Python that it is a real yes ✅
GEMINI : "call place_order(id)"
GENIE  : order placed 🎉
```

### Why safety lives in Genie's code

- Gemini is smart but **not trustworthy**. It can misunderstand, or be tricked by hidden text in restaurant data.
- So Gemini can only **suggest**. Our code decides what actually happens.
- **Analogy:** Gemini is a clever new employee. Genie is the company system with locks on the doors.

---

## 7. Is Genie a machine-learning model?

- **No.** Genie is plain Python code: a loop, some if-checks, and API calls. No training, no model files.
- It is called an **AI agent**: a program that uses an LLM to decide, then acts using tools.
- Genie runs on **our server**, not in the browser. If it ran in the browser, the Gemini key would be visible to anyone.

| Part | ML? | Where it runs |
|---|---|---|
| Gemini | ✅ Yes (LLM) | Google's servers |
| Genie | ❌ No (plain code) | Our backend server |
| React website | ❌ No (just the screen) | User's browser |

### The agent loop (simple form)

```python
while True:
    answer = ask_gemini(chat_history, tools)   # Gemini thinks
    if answer is a final message:
        send it to the user and stop
    else:                                      # Gemini wants a tool
        check safety rules                     # our code
        result = call_mcp_tool(answer.tool)    # our code acts
        chat_history.append(result)            # Gemini sees the result
```

---

## 8. The database

### Who is connected to it?

- The database is connected to the **backend**.
- The **MCP server is part of the backend**. It is the same FastAPI program at the path `/mcp`, not a separate machine.
- **Only `services/` talks to the database.** Everything else goes through services.

| Part | Talks to the DB directly? |
|---|---|
| Gemini | ❌ Never |
| Genie | ❌ No, uses MCP tools |
| MCP server | ❌ No, calls services |
| Website routes (`/api`) | ❌ No, call services |
| **services/** | ✅ **Yes, the only one** |

- **Golden rule:** everything goes through one door, so nobody can skip a guardrail.

```
 ┌──────────── ONE BACKEND (FastAPI) ────────────┐
 │  /api routes        /mcp server  ◄── Genie     │
 │        └──────┬──────┘                         │
 │               ▼                                │
 │          services/   (rules + DB work)         │
 │               ▼                                │
 │          SQLAlchemy  (Python ↔ SQL translator) │
 └───────────────┼────────────────────────────────┘
                 ▼
            DATABASE  (SQLite locally, Postgres on Neon online)
```

### Two new words

- **SQLAlchemy (ORM):** a translator. We write Python, and it turns it into SQL.
  `Dish.price < 300` → `SELECT * FROM dishes WHERE price < 300`
- **SQLite vs Postgres:** both are table databases. SQLite is a single file on the laptop, used while building. Postgres (on Neon) is an online database, used when deployed. We switch by changing `DATABASE_URL` in `.env`.

### Tables (like linked Excel sheets)

**From the dataset (fixed):**

| Table | Holds |
|---|---|
| `restaurants` | 120 rows: id (R001…), name, city, cuisine, location, rating, is_open, price band, description |
| `dishes` | 3,000 rows: id (D0001…), restaurant_id, name, veg_type, jain_friendly, spice_level, allergens, price, prep time |

**Created by our app (filled during use):**

| Table | Holds |
|---|---|
| `users` | name, email, hashed password, city, diet, allergens, location |
| `tokens` | bearer "tickets" that identify the user |
| `cart_items` | user + dish + quantity |
| `order_previews` | confirmation id, user, cart hash, total, expiry time, used or not |
| `orders` | user, restaurant, total, time placed, status |
| `order_items` | dishes and quantities inside each order |

**How they link:**

```
users ──< cart_items >── dishes >── restaurants
  │
  ├──< orders ──< order_items >── dishes
  │
  └──< order_previews
```
(`──<` means one-to-many. Example: one user has many orders.)

- **`seed.py`** fills `restaurants` and `dishes` once from the JSON files.
- The other tables fill up as people use the app.
- *Final columns are decided when we write `models.py`.*

---

## 9. Our services vs the Go repository pattern

- In Go we often have three layers: **handler → service → repository → DB**.
- We **merge service + repository** into one `services/` layer to keep it simple.
- So `services/cart.py` does both: **checks the rules** and **saves to the database**.
- SQLAlchemy already hides raw SQL, which covers part of the repository job.

| Go | Our project |
|---|---|
| handler | `api/*_routes.py` and `mcp_server.py` |
| service + repository | `services/*.py` |
| model / struct | `models.py` |

---

## 10. One-line answers for judges

- **What is MCP?** *A standard "USB port" that lets any AI assistant use our food-ordering tools, with a per-user bearer token.*
- **Genie vs Gemini?** *Gemini understands language and decides which tool to call. Genie is our code that runs the tools, enforces every safety rule, and talks to the user. The LLM never touches data directly.*
- **Is Genie a model?** *No. It is an AI agent written in plain Python on our server. Gemini is its reasoning engine, and MCP tools are its hands.*
- **How is the key kept safe?** *It lives in `.env`, which git ignores, and in Render's environment settings. Never in code or the browser.*
- **Architecture?** *Thin handlers (REST and MCP) and one services layer holding business rules and DB access, so every entry point shares the same guardrails.*
