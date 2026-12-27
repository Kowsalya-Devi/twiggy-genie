# Twiggy Genie: architecture

Twiggy Genie takes food orders by chat. There are two ways in: our own web app, where our agent **Genie** does the talking, and any AI assistant that supports MCP. Both use the same tools, the same rules and the same database.

The main design decision: **the AI suggests, code decides.** Every rule that protects the user is Python code that runs whatever the AI says.

## The parts

```mermaid
flowchart LR
  subgraph Clients
    W["Web app<br/>React"]
    X["Claude, Cursor,<br/>MCP Inspector"]
  end
  subgraph Server["One FastAPI server"]
    G["Genie agent"]
    M["/mcp<br/>11 tools"]
    A["/api<br/>REST"]
    S["Services<br/>search, cart, orders,<br/>guardrails, injection filter"]
  end
  L["Gemini"]
  D[("Postgres")]
  W -- "chat (SSE)" --> G
  W -- "cart, profile, orders" --> A
  X -- "bearer token" --> M
  G <--> L
  G -- "MCP client" --> M
  M --> S
  A --> S
  S --> D
```

| Part | Job | Code |
|---|---|---|
| Web app | Chat, live cart, tool trace, order tracking | [frontend/src](frontend/src) |
| Genie agent | Runs the conversation: asks Gemini for the next step, calls the tool, repeats | [agent/genie.py](backend/app/agent/genie.py) |
| Yes check | Decides whether the user really confirmed | [agent/confirm.py](backend/app/agent/confirm.py) |
| MCP server | Offers the shop as 11 typed tools | [mcp_server.py](backend/app/mcp_server.py) |
| REST API | Login, profile, cart, orders, test tokens | [api](backend/app/api) |
| Services | All business rules | [services](backend/app/services) |
| Database | Users, menu, carts, orders, conversations | [models.py](backend/app/models.py) |

The REST API and the MCP tools are thin wrappers around the services. Genie reaches the shop only through `/mcp`, exactly as an outside assistant does. So there is no route that skips a rule.

## What happens when you order

```mermaid
sequenceDiagram
  actor U as User
  participant G as Genie (Python)
  participant L as Gemini
  participant T as MCP tools
  U->>G: something spicy under 300
  G->>L: message, profile, cart, tool list
  L-->>G: call search_restaurants
  G->>T: search_restaurants
  T-->>G: matching dishes, already filtered for diet and allergies
  G->>L: results
  L-->>G: call add_to_cart, then preview_order
  G->>T: add_to_cart, preview_order
  T-->>G: bill and confirmation id
  G-->>U: the bill, and "Shall I place this order?"
  Note over G,L: The turn ends here. Gemini cannot continue.
  U->>G: yes
  G->>G: is_yes() checks the reply, without AI
  G->>T: place_order with the confirmation id
  T-->>G: order placed
  G-->>U: confirmation, then live status updates
```

1. **The agent loop** is about 50 lines of plain Python with no framework. Gemini gets at most 8 steps for each message, so it cannot run forever.
2. **The bill is written by code** from the real cart, so the AI cannot misquote a price.
3. **The preview ends the turn.** The next step depends on what the user says, not on the AI.
4. **A "yes" costs no AI call.** Python checks the reply and places the order itself.

## The tools

| Kind | Tools |
|---|---|
| Read | `search_restaurants`, `get_menu`, `view_cart`, `track_order`, `get_profile`, `get_usual` |
| Change the cart | `add_to_cart`, `update_cart_item` |
| Order | `preview_order`, `place_order`, `cancel_order` |

Inputs and outputs are typed with Pydantic. A refusal comes back as a fixed code and a sentence, such as `ALLERGEN_VIOLATION`, so an assistant can explain it. Each call identifies the user by their bearer token, and an order that belongs to someone else is reported as not found.

## Safety

| Risk | What stops it |
|---|---|
| Ordering without consent | `place_order` needs a confirmation id from `preview_order`. The id belongs to one user and one exact cart, works once, and expires after 5 minutes. |
| The AI deciding you said yes | Gemini is never given `place_order`. If it asks for it anyway, the call is refused. |
| "Yes, but make it two" | `is_yes()` accepts only a clear yes. Any other word sends the message back to the agent as a change. |
| Unsafe food | Diet and allergens are checked when a dish is added, again at the preview, and again when the order is placed. |
| Large orders | Above ₹2,000, a second confirmation is required. |
| Hidden instructions in restaurant text | Sentences that talk to the AI are removed before any AI sees them. Even if one got through, it could not order without a confirmation id or change the address, because no tool accepts an address. |
| Double clicks | One atomic database update claims the confirmation id, so only one order is created. |

## Data

```mermaid
erDiagram
  USER ||--o{ AUTH_TOKEN : has
  USER ||--o{ CART_ITEM : has
  USER ||--o{ ORDER_PREVIEW : confirms
  USER ||--o{ ORDER : places
  USER ||--o| CONVERSATION : has
  RESTAURANT ||--o{ DISH : serves
  RESTAURANT ||--o{ ORDER : receives
  DISH ||--o{ CART_ITEM : "is in"
  ORDER ||--|{ ORDER_ITEM : contains
```

An order keeps its own copy of each dish's name and price, so later menu changes do not alter old orders. Passwords are stored only as bcrypt hashes.

## Design choices and trade-offs

| Choice | Why | What we gave up |
|---|---|---|
| Genie uses our own MCP server | Proves the tools work, and one set of rules covers everyone | A little extra time for each tool call |
| No agent framework | Every step can be read, tested and explained | We wrote retries and streaming ourselves |
| Order status calculated from the time since ordering | No background job to fail, and it survives restarts | It is a simulation, not real delivery data |
| Server-Sent Events for live updates | One-way updates are all we need, over plain HTTP | No messages from browser to server on the same connection |
| One server for website, API and MCP | One address and one deployment | The parts cannot be scaled separately |
| Two Gemini models | If the main one is busy, the backup answers | Wording can differ slightly between them |

## Testing and deployment

- **Automated tests** cover guardrails, confirmation ids, prompt injection, the simulator, the MCP contract and the agent loop. GitHub Actions runs them on SQLite and Postgres at every push, then builds and starts the Docker image.
- **Evals** run 40 sample requests and 16 trap cases against the real agent. Code checks the resulting carts and orders. See the [results](backend/evals/results.md).
- **Deployment** is one Docker image on Render with a Postgres database on Neon. Render deploys a push to `main` only after its tests pass.

## Known limits

- Other assistants run their own chat, so our server cannot see whether they asked the user before calling `place_order`. The tool is marked as destructive, so clients can ask for approval, and its result still depends on a valid confirmation id.
- Login tokens do not expire yet. A real product would expire them and store only their hashes.
- We run on Gemini's free tier, so many people chatting at once can hit its rate limit. Genie then switches models, waits briefly, and finally asks the user to try again.
