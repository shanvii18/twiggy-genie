# Twiggy Genie

**Say what you want to eat. Genie finds it, shows you what it checked, and orders only after your yes.**

Diet, allergies, budget and the user's consent are enforced by code, so they hold even if the
language model is wrong or tricked. The same rules serve the web page, the REST API and any MCP client.

- **Live link:** not deployed yet
- **Built with:** FastAPI, MCP (Streamable HTTP), Postgres, Gemini, plain HTML/CSS/JS

| On a phone | The safety receipt | A trick being refused |
|---|---|---|
| ![Landing page on a phone](docs/screenshots/phone-1-landing.png) | ![Safety receipt](docs/screenshots/phone-3-receipt.png) | ![Refused attack](docs/screenshots/desk-5-trick.png) |

The screenshots were taken in basic mode (no AI model key).

## Try it in 30 seconds

1. Open the site and press **Try demo**. You are a vegetarian with a peanut allergy in Bengaluru, budget ₹500.
2. Press **Spicy, under ₹300, in 40 minutes**. Read the safety receipt.
3. Press **Yes, place order** and watch the tracker (about 25 seconds per step).
4. Press **New chat**, then **Try to trick Genie**.

No preset passwords: use **Try demo**, or sign up with any email.

## Use it from an MCP client

Get a test token:

```bash
curl -s -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
```

Replace `localhost:8000` with the deployed host once there is one.

**MCP Inspector**

```bash
npx @modelcontextprotocol/inspector --cli http://localhost:8000/mcp --transport http \
  --header "Authorization: Bearer TOKEN" --method tools/list
```

**Cursor** (`mcp.json`)

```json
{"mcpServers": {"twiggy": {"url": "http://localhost:8000/mcp", "headers": {"Authorization": "Bearer TOKEN"}}}}
```

**Claude Desktop** (`claude_desktop_config.json`, through the `mcp-remote` bridge)

```json
{"mcpServers": {"twiggy": {"command": "npx",
  "args": ["mcp-remote", "http://localhost:8000/mcp", "--header", "Authorization: Bearer TOKEN"]}}}
```

Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`,
`place_order`, `track_order`, `cancel_order`.

Checked with MCP Inspector on a local server. The Cursor and Claude Desktop settings above have not been tried yet.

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
| Genie agent, safety receipt, live tracking | Built, **not yet run with a real model** |
| Hindi and Hinglish | Code reads Hinglish limits and yes/no. Replies depend on the model, **not yet checked** |
| Voice input and spoken replies | Built on the browser's speech API, **not tested with a microphone** |
| "Your usual" | Done |
| Eval runner and `/evals` page | Built, **no real-model results yet** |
| Public deployment | **Not done** |
| Group orders | Not built, on purpose |

## Eval results

None yet. `python -m evals.run` runs 51 cases (the 40 given intents, 6 multi-turn, 5 attacks) with the
real model, judged by code. It saves nothing without a real model, so there are no placeholder numbers.

## Known limits

- In a third-party MCP client the server cannot prove that a human said yes. It can only force a preview
  and a second step (and `extra_confirmation` above ₹2,000 or the budget).
- Rate limits are per server and in memory. The address comes from `X-Forwarded-For`, which a caller can
  fake, so the daily model-call cap is the real spending guard. Someone could use that cap up.
- No geocoding: every user sits at their city centre, so delivery times are estimates.
- Fish is not tracked as an allergen. Genie never promises a dish is fish-free.
- Tables are created at start. There are no database migrations.

More: [ARCHITECTURE.md](ARCHITECTURE.md), [AI usage log](docs/AI_USAGE.md), [what broke](docs/WHAT_BROKE.md).
