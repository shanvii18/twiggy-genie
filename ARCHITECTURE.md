# Architecture

One Python app, one deploy.

```mermaid
flowchart LR
  C[MCP client] -->|bearer token| M["/mcp : 8 tools"]
  U[Web page] -->|SSE| G["/api/chat : Genie agent"]
  U -->|REST| R["/api : cart, orders"]
  A[Attack Lab page] -->|/api/attacks| X[attacks.py]
  X -->|real MCP protocol, in process| M
  G <--> L[Gemini, with fallback model]
  G --> Q[guard.py]
  Q -->|real MCP protocol, in process| M
  M --> S[services.py : every rule]
  R --> S
  S --> D[(Postgres)]
```

`app/services.py` holds the business and safety rules. REST routes and MCP tools only call it.
Genie orders food only through `/mcp`, so it has no shortcut around the rules.
`app/genie/guard.py` adds what only a chat knows (wishes said in this chat, whether the user said
yes). It can only make things stricter.

## Showing the rules at work

- **Attack Lab** (`app/attacks.py`): six scripts that call `/mcp` directly with a new user and no model
  or chat guard in between, so a refusal comes from `services.py` alone. It reads the database only
  to pick a target dish. The verdict is taken from the last real error code.
- **Blocked dishes:** when every dish the words name is unsafe, `services.py` says why and offers the
  closest safe one (within the asked limits, then similar name, same restaurant, cuisine, price).
- **How Genie decided:** the agent sends each step with its measured time, and `timeline.py` lists
  what was checked from the arguments sent and the result returned. It is not the model's account.

## Data model

```mermaid
erDiagram
  users ||--o{ cart_items : has
  users ||--o{ confirmations : previews
  users ||--o{ orders : places
  users ||--o| conversations : chats
  restaurants ||--o{ dishes : serves
  dishes ||--o{ cart_items : in
  orders ||--o{ order_items : contains
```

`llm_usage` counts model calls per day. `order_items` copies name and price at order time.

## One order's journey

1. "Something spicy under ₹300" reaches `/api/chat`. Code reads the limits from the words.
2. The model asks for `search_restaurants`. The guard forces the stated limits into the arguments.
3. Code filters by city, open, diet, allergens and limits, ranks, and writes a reason for each dish.
4. `add_to_cart` checks diet and allergens again.
5. `preview_order` checks everything again and returns a safety receipt and a confirmation id.
6. The user says yes. Code, not the model, decides that it was a yes, in a later message than the preview.
7. `place_order` checks again, claims the confirmation and the cart rows, and creates the order in one transaction.
8. The status is computed from the order time whenever it is read.

## Decisions and trade-offs

| Decision | Why | What it costs |
|---|---|---|
| Web accounts may mix restaurants in one cart (one order each); eval tokens may not | People want sweets from one shop and dinner from another; the contest contract keeps one restaurant per cart | Two behaviours to test |
| `is_open` decides whether a restaurant takes orders; `open_hours` is shown only | The dataset README defines it that way | Hours may look contradictory |
| ETA = slowest dish + `ceil(km × 1.3 / 25 × 60)` | 1.3 turns a straight line into road distance, 25 km/h is a city average | No traffic, user at city centre |
| Total = sum of dish prices | "Under 300" means one clear thing | No fees or tax |
| One restaurant per cart, never cleared silently | No surprise loss | One extra step to switch |
| Status computed from timestamps | Survives restarts, no background worker | Demo timing, not real tracking |
| Cancel only in PLACED or ACCEPTED | Food is being cooked after that | |
| Restaurant `description` is never returned | 8 rows hide injections; a filter could be dodged | We lose the marketing text |
| No tool takes address, diet or user id | Injected text has nothing to change | Profile changes need the web or REST |
| Confirmation: random, one user, 10 minutes, single use, cart hash | Stops fake, stale and double orders | A second preview after any change |
| Code filters and ranks, the model understands and explains | Predictable and cheap | Less "creative" picking |
| A web visitor who only asks is shown choices; code refuses the add | Nobody finds food in their cart that they did not choose | One more tap. Test tokens keep act-and-preview, as the contest intents expect |
| Moods and "surprise me" are read by code and run through the same guard and MCP tools | Works when the model is busy, and cannot skip an allergy or the yes | Only the listed words are understood |
| Chat memory is plain text of 8 turns plus the dishes shown | Small prompts, works across models | The model forgets older detail |

## At 100x traffic

- Several app instances behind a load balancer. The app keeps no session, so this works today, except
  rate limits, which would move to Redis.
- A connection pooler (Neon has one), migrations (Alembic), and search filtered in SQL: today it reads
  one city's dishes and filters in Python, which is fine for 3,000 dishes and not for millions.
- Tracking by a push queue instead of each open page polling the database every 2 seconds.
- Database sessions in the chat stream are synchronous; move them to threads or an async driver.
- Per-user model budgets instead of one global daily cap.
