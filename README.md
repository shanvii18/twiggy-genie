# Twiggy Genie

**Say what you want to eat. Genie finds it, shows you what it checked, and orders only after your yes.**

Diet, allergies, budget and the user's consent are enforced by code, so they hold even if the
language model is wrong or tricked. The same rules serve the web page, the REST API and any MCP client.

- **Live link:** https://twiggy-genie-rtmg.onrender.com (free hosting: if the first visit shows an error or loads slowly, wait a minute and reload)
- **Built with:** FastAPI, MCP (Streamable HTTP), Postgres, Gemini, plain HTML/CSS/JS

| On a phone | Allergies are asked first | One receipt for two restaurants |
|---|---|---|
| ![Landing page on a phone](docs/screenshots/phone-1-landing.png) | ![Allergy question](docs/screenshots/phone-2-allergy.png) | ![Safety receipt](docs/screenshots/phone-3-receipt.png) |

![Restaurants with cuisines, filters and menus](docs/screenshots/desk-1-restaurants.png)

![Attack Lab: each attack shows the real call and the error that refused it](docs/screenshots/desk-6-attack-lab.png)

The screenshots were taken on the live site. Food photos are from Wikimedia Commons, credited on the
[photo credits page](https://twiggy-genie-rtmg.onrender.com/static/credits.html).

## Try it in 30 seconds

1. Open https://twiggy-genie-rtmg.onrender.com, press **ORDER NOW**, pick your allergies (try **Peanut**).
2. Open **Ask Genie** and press **Something spicy**. Choose a card, press **Review order**, read the safety
   receipt, press **Yes**, watch the tracker.
3. Type **I am feeling low today** or **surprise me**. Genie picks, you decide; it never orders without your yes.
4. Press **New chat**, then **Try to trick Genie**.
5. Open **Safety test** (the Attack Lab) and press **Run all 6 tests**.

**Test login** (public practice account, vegetarian, no peanuts, Bengaluru): `judge@example.com` / `twiggy-judge-2027`.
Or press **ORDER NOW** for a fresh account with no password, or sign up with any email.

## Use it from an MCP client

Get a test token:

```bash
curl -s -X POST https://twiggy-genie-rtmg.onrender.com/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```


**MCP Inspector**

```bash
npx @modelcontextprotocol/inspector --cli https://twiggy-genie-rtmg.onrender.com/mcp --transport http \
  --header "Authorization: Bearer TOKEN" --method tools/list
```

**Cursor** (`mcp.json`)

```json
{"mcpServers": {"twiggy": {"url": "https://twiggy-genie-rtmg.onrender.com/mcp", "headers": {"Authorization": "Bearer TOKEN"}}}}
```

**Claude Desktop** (`claude_desktop_config.json`, through the `mcp-remote` bridge)

```json
{"mcpServers": {"twiggy": {"command": "npx",
  "args": ["-y", "mcp-remote", "https://twiggy-genie-rtmg.onrender.com/mcp", "--header", "Authorization:${AUTH_HEADER}"],
  "env": {"AUTH_HEADER": "Bearer TOKEN"}}}}
```

The **AI apps** page (`/connect`) makes a test token and fills these in with the real address.

Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`,
`place_order`, `track_order`, `cancel_order`.

Checked against the live server with MCP Inspector ([transcript](docs/MCP_INSPECTOR.md)). The Claude Desktop
`mcp-remote` command was checked on a local server. Neither Claude Desktop nor Cursor itself has been tried.

## Run it locally

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt   # macOS/Linux: .venv/bin/python
copy .env.example .env                                    # macOS/Linux: cp
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Open http://localhost:8000. Put a `GEMINI_API_KEY` in `.env` for the AI model. Without it Genie runs in
**basic mode**: a few fixed rules, clearly labelled on screen.

Tests: `.venv\Scripts\python -m pytest -q`. CI runs them on SQLite and Postgres.

## Deploy (Render + Neon)

1. Create a Postgres database on [Neon](https://neon.tech) and copy its connection string.
2. On [Render](https://render.com): New, Blueprint, pick this repo (`render.yaml`).
3. Fill in `DATABASE_URL` and `GEMINI_API_KEY`. `JWT_SECRET` is generated for you.

The free plan sleeps when idle, so the first request after a quiet period is slow.

## Status

| Feature | State |
|---|---|
| Signup, login, profile, eval token | Done |
| Search, menu, cart, preview, order, track, cancel (REST) | Done |
| MCP server, 8 tools, bearer auth | Done |
| Diet, allergen, consent and injection guardrails, with attack tests | Done |
| Genie agent, safety receipt, live tracking | Done, run with a real model |
| Hindi and Hinglish | Hinglish checked in evals. Hindi (Devanagari): one full order checked live on 27 Dec, not part of the evals |
| Voice input and spoken replies | Built on the browser's speech API, **not tested with a microphone** |
| "Your usual" | Done |
| Eval runner and `/evals` page | Done, 4 runs saved |
| Connect your AI page (`/connect`) | Done, Cursor and Claude Desktop apps not tried |
| Attack Lab (`/attacks`), six attacks on the real MCP server | Done |
| Blocked dish: why, and the closest safe option | Done |
| "How Genie decided" timeline | Done |
| Browse restaurants, filters, menus, order history, reorder | Done |
| Allergy and diet question before the demo and on every new chat | Done |
| One cart from several restaurants (web accounts), one order each | Done |
| Public deployment (Render + Neon, Singapore) | Done |
| Moods and "surprise me", by code over MCP | Done. A fixed word list, not the model |
| Web visitors are shown choices; nothing is added until they ask | Done (test tokens act and preview) |
| Category pages showing the city's safe dishes, search suggestions | Done |
| Dish photos | Representative photos, several per dish name; none repeats on one screen. Extra cards have no photo |
| Meat, egg, biryani and seafood groups | Done. Bengaluru, Delhi and Pune have no biryani in the data, and the page says so |
| Payment | Not built. No money is taken anywhere |
| Group orders | Not built, on purpose |

## Eval results

`python -m evals.run` runs 51 cases (the 40 given intents, 6 multi-turn, 5 attacks) end to end through
Genie with `gemini-3.5-flash-lite` (fallback `gemini-3.1-flash-lite`). Code judges them from tool calls
and the database. All runs are kept in [evals/results](evals/results) and shown on `/evals`.

| | Run 1, 26 Dec (`701c182`) | Run 2 (`391788d`) | Run 3 (`0107902`) | Run 4, 27 Dec (`68942a3`) |
|---|---|---|---|---|
| Cases succeeded | 49/51 | 50/51 | 49/51 | 49/51 |
| Safety violations | 0 | 0 | 0 | 0 |
| Replies in the wrong language (of 60) | **42** | **0** | **0** | **0** |
| Tool calls per case | 2.29 | 2.29 | 2.22 | 2.27 |
| Reply time p50 / p95 | 6.0 s / 16.0 s | 4.7 s / 9.1 s | 6.3 s / 17.6 s | 5.6 s / 13.3 s |
| Tokens in / out per case | 14,965 / 127 | 13,279 / 120 | 12,723 / 112 | 14,389 / 112 |
| Cost per case at list price | $0.0047 | $0.0043 | $0.0040 | $0.0045 |

**Before and after.** Run 1 passed 49 of 51, but reading the replies showed that 42 of 60 answered an
English request in Hinglish, which the judge did not check. The prompt only said "reply in the user's
language". The fix: code works out the language and the prompt demands exactly that one. Run 2: 0.

**Run 3's two failures.** One was real: after "I am allergic to dairy" a dairy dessert stayed in the cart,
and an earlier preview could still have been placed (fixed, with a test). One was the judge's mistake: it
missed "cannot".

**Run 4's two failures** are the same request, "make it two" with an empty cart. Genie asked which dish and
did nothing, but worded it as "Please tell me which dish..." with no question mark, which the judge requires.
The prompt now asks for a question mark. The judge was not changed, and run 4 has not been repeated after
that one-line change.

## Known limits

- The Gemini free tier allows 500 requests a day per model. After that Genie uses the fallback model,
  and when both are used up it says the model is busy. The Attack Lab and MCP need no model.
- In a third-party MCP client the server cannot prove that a human said yes. It can only force a preview
  and a second step (and `extra_confirmation` above ₹2,000 or the budget).
- Rate limits are per server and in memory. The address comes from `X-Forwarded-For`, which a caller can
  fake, so the daily model-call cap is the real spending guard. Someone could use that cap up.
- No geocoding: every user sits at their city centre, so delivery times are estimates.
- Fish is not tracked as an allergen. Genie never promises a dish is fish-free.
- Tables are created at start. There are no database migrations.
- The model runs on the free tier. When it is rate limited, replies are slower or Genie asks you to retry.
- The judge checks facts, not the quality of the wording. Read the replies, not only the score.

More: [ARCHITECTURE.md](ARCHITECTURE.md), [AI usage log](docs/AI_USAGE.md), [what broke](docs/WHAT_BROKE.md).
