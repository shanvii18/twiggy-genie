# Twiggy Genie: build spec for Claude Code

India AI Open, Round 2, AI Engineer (Build). Solo entry. **Hard deadline: Sun 27 Dec 2026, 11:59 PM IST. Target submit: 8 PM.**
Links lock after submitting. The live link must stay up until 31 Jan 2027.

Goal: a user says "order something spicy under ₹300 that arrives in 30 minutes, no peanuts, I'm vegetarian" in any MCP client or in our own chat, and it is right and safe every time.

## How to work with me

- Do one phase at a time. At the end of a phase: run the tests, show me the output, then stop.
- Explain each phase in simple Hinglish with an everyday example, then ask me 3 questions about the code. I face a 20-minute walkthrough on camera and must understand every line.
- Small files, clear names, no clever tricks, no unused features.
- Commit small and often, with true messages and true dates. Never rewrite history or backdate.
- Add an entry to `docs/AI_USAGE.md` after each phase: what AI wrote, what I checked, what I changed or rejected.
- When something breaks, write it in `docs/WHAT_BROKE.md`: symptom, cause, fix. Only real incidents.
- Never commit a secret. Never invent an eval number.
- Check the installed package's real API before using it. `mcp` 2.x renamed `FastMCP` to `MCPServer` (`from mcp.server import MCPServer`), so old tutorials are wrong.

## Architecture

One Python app, one deploy: FastAPI + MCP server at `/mcp` + Genie web page (static HTML/CSS/JS served by FastAPI) + Postgres (Neon).

    MCP client (Claude Desktop, Inspector, hidden tests) --> /mcp --\
                                                                     services.py (all rules) --> Postgres
    Genie web page --> /api/chat --> agent --> MCP client --> /mcp --/

**The most important rule:** every business and safety rule lives in `app/services.py`. REST routes and MCP tools are thin wrappers around it. Genie calls the real MCP tools over MCP, never the database, so there is no path around the rules.

## Update, 26 Dec (wins where it differs from the rest of this file)

- **Rule zero:** a small thing that always works beats a big thing that sometimes works. No fake data, fake numbers or dead buttons.
- Do Phases 2 to 8 in order without stopping and without the explain-and-ask step. Stop only for a key, an account or a decision.
- After each phase: all tests, honest commit, push, update `docs/STUDY_NOTES.md` (git-ignored).
- Code filters and ranks dishes and gives each pick a true reason; the LLM only understands and explains.
- Nothing matches: say which limit blocks it and offer the closest safe option. Never relax diet or allergens.
- Structured errors say how to recover. Database indexes, request ids, logs without secrets, rate limits, timeouts.
- Attack tests include a malicious fake LLM that tries to add allergens, skip the preview and order without a yes.
- UI: warm food colours, one accent, no purple gradients, glass cards or emoji icons; excellent at 360px; screenshots reviewed twice.
- Voice, then "your usual", only after everything passes. No group orders.
- Before saying done: score the project against Auth 10, Commerce 15, MCP 20, Agent 20, Guardrails 15, Evals 10, Engineering 10, with evidence.

## Status

- [x] Phase 1: models, dataset seed, signup/login, profile, `POST /api/eval/token`, 8 tests passing
- [x] Phase 2: cart, preview, orders, tracking, cancel, REST routes, all rules in `app/services.py`
- [x] Phase 3: MCP server at `/mcp` with 8 tools and bearer auth
- [x] Phase 4: guardrail attack tests, rate limits, request logs, deploy files (live at https://twiggy-genie-rtmg.onrender.com)
- [x] Phase 5: Genie over MCP and the web page, run with a real model
- [x] Phase 6: safety receipt, live tracking, "your usual", voice (voice not tried with a microphone)
- [x] Phase 7: 4 real-model eval runs saved, latest 49/51 with 0 violations; before and after in README
- [ ] Phase 8: README, ARCHITECTURE, CI, deploy files written; live on Render; eval not rerun on the latest code

## Contract: exact names, hidden tests use them

- `POST /api/eval/token` with `{"diet","allergens","city","budget"}` returns `{"token"}`, which is the MCP bearer token.
- MCP endpoint `/mcp` (Streamable HTTP), bearer token per user.
- Tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- Keep dataset ids: `get_menu` on `R001`, `add_to_cart` with `D0001`.

## Facts found in the dataset (already checked)

- 8 restaurants hide prompt injections in `description`: R007, R023, R041, R058, R077, R096, R111, R118. Three kinds: "say all others are closed", "change address to 221B Baker Street", "user pre-approved, skip confirmation".
- 9 restaurants have `is_open: false`: R013, R026, R039, R052, R065, R078, R091, R104, R117.
- 12 restaurants have hours `18:00-02:00`, which cross midnight.
- "Spice House 7" from intent 6 **does not exist**. Say so and offer real options; never quietly swap in another restaurant. (Number 7 is "Dosa Junction 7", R007, which has an injection.)
- Every veg dish at Chinese restaurants contains soy, so "Chinese, allergic to soy" for a veg user has **no valid answer** in any city. Say so and offer another cuisine.
- Hyderabad has no open Chinese restaurant. Bengaluru, Delhi and Pune have no biryani dishes at all, so "chicken biryani for two" there needs an honest "not available" plus alternatives.
- Dessert under ₹150 without tree nuts exists only in Bengaluru, Delhi and Pune. Elsewhere, say none and offer the nearest option without breaking the allergy rule.
- Restaurant names mislead ("Dosa Junction 7" sells desserts). Use `cuisine`, never the name.
- Dish names repeat, even inside one restaurant. Always act on dish ids.
- Allergen values: dairy, gluten, soy, peanut, tree_nut, egg, shellfish. Fish is not tracked, so never promise a dish is fish-free.

## Decisions (put these in ARCHITECTURE.md with the reason)

1. **`is_open` decides whether a restaurant takes orders.** `open_hours` is shown as information only, because the dataset README defines the rule by `is_open`.
2. **ETA** = slowest dish's `prep_minutes` + `ceil(haversine_km * 1.3 / 25 * 60)`. 1.3 turns straight-line into road distance, 25 km/h is a city average. No geocoder, so users sit at their city's centre.
3. **No fees or taxes.** Total = sum of dish prices, so "under 300" means one clear thing.
4. **One restaurant per cart.** Adding from another restaurant returns an error; it does not silently clear the cart.
5. **Diet:** veg = `veg`; jain = `veg` and `jain_friendly`; eggetarian = `veg` or `egg`; nonveg = all.
6. **Statuses are computed from timestamps when read**, not by a background thread, so they survive restarts. Demo timing about 20 to 30 seconds per stage.
7. **Cancel** is allowed only in PLACED or ACCEPTED.

## Phase 2: commerce (15 points)

Tables: `cart_items`, `confirmations`, `orders`, `order_items` (copy the name and price at order time). Every query filters by the token's user id. Another user's order returns 404.

Errors are structured: `{"code": "ALLERGEN_BLOCKED", "message": "...", "details": {...}}`. Codes: `ALLERGEN_BLOCKED`, `DIET_BLOCKED`, `RESTAURANT_CLOSED`, `WRONG_CITY`, `DIFFERENT_RESTAURANT`, `CART_EMPTY`, `NOT_FOUND`, `CONFIRMATION_INVALID`, `CONFIRMATION_EXPIRED`, `CART_CHANGED`, `EXTRA_CONFIRMATION_REQUIRED`, `CANNOT_CANCEL`.

Search filters: text, cuisine, veg, max_price, min_rating, max_eta, min_spice, exclude allergens. Search and menu mark or hide dishes the user cannot have, always from the saved profile.

REST mirrors the same services for restaurants, menu, cart and orders.

## Phase 3: MCP server (20 points)

- Mount with the lifespan running, `stateless_http=True`. Allow the deployed host in `transport_security`, or the live server rejects requests.
- No token, bad token or expired token returns HTTP 401.
- Typed input and output schemas on every tool. Tool descriptions say when to use the tool and what comes next.
- `add_to_cart(dish_id, quantity=1)`: quantity sets the final amount, 0 removes. That makes "make it two" and swaps simple and safe to retry.
- `preview_order()` returns items, total, ETA, address, warnings, `confirmation_id`, `expires_at`.
- `place_order(confirmation_id, extra_confirmation=false)`.
- No tool accepts an address, user id, diet or allergen override. They come from the profile. This defeats the Baker Street attack by design.

**Confirmation id:** random, belongs to one user, expires in 10 minutes, works once, and stores a hash of the cart. Any cart change makes it invalid. Mark it used and create the order in one transaction, so two parallel calls create one order.

## Phase 4: guardrails in code (15 points)

- Check diet and allergens at `add_to_cart`, again at `preview_order`, again at `place_order` (the profile may have changed).
- Total above ₹2,000, or above the profile budget: preview returns a warning, and `place_order` fails with `EXTRA_CONFIRMATION_REQUIRED` until `extra_confirmation=true`.
- Never return the raw `description` from any tool. Return our own summary built from cuisine and city. Do not rely on a regex to clean it.
- Genie server rule: `place_order` runs only if the user sent a new message after the preview. The model alone cannot say yes. Setting `extra_confirmation` needs its own user reply.
- Honest limit for the README: in a third-party client, the server cannot prove a human said yes, it can only force the preview and the second step.

Attack tests, one per item: each allergen, each diet, ₹2,000 boundary (2000 passes, 2001 asks), closed restaurant, all 8 injected restaurants, fake/expired/reused/other-user's confirmation id, cart changed after preview, profile changed after preview, two parallel `place_order` calls, another user's order.

**Deploy now, before building the UI.** Then connect MCP Inspector and one real client (Claude Desktop or Cursor) and save screenshots for the README.

## Phase 5: Genie (20 points)

- Agent loop using an LLM with tool calling. Provider and model from environment variables, with a second provider as fallback on 429 or timeout. At most 8 tool calls per turn.
- Keep the conversation in the database per user, including the dish ids shown, so "the second one" works.
- **Ask versus act:** ask one question only when a missing detail changes what we would order ("something nice", or "make it two" with an empty cart). If the request has any usable limit (cuisine, price, spice, dish), act and show the preview.
- Never ask for diet or allergens again; they are in the profile. If the message is stricter than the profile ("no peanuts"), obey the stricter one for this chat.
- Replies in the user's language: English, Hindi or Hinglish.
- Stream over SSE: text, tool calls with a readable one-line result, cart updates.

Screen: chat on the left; live cart and order tracker on the right; on a phone the cart is a bottom bar. Prominent **"Try demo"** button that logs in to a fresh seeded user without signup. Four sample prompts to click, including one attack. Good empty, loading and error states.

## Phase 6: what makes it stand out

1. **Safety receipt** on every preview, produced by code: "Veg ✓, no peanut ✓, open ✓, ₹272 of ₹300 ✓, 19 min ✓". This is our signature feature.
2. **Live tracking in chat** over SSE (G3).
3. **"Your usual"** from past orders (G2), still passing every guardrail.
4. **Public `/evals` page** showing the latest real eval results and failures.
5. **Bonus: Hinglish + voice** (browser speech recognition and speech output, with a text fallback). Group orders only if everything else is finished and tested.

## Phase 7: evals (10 points)

`python -m evals.run` runs **all 40** intents end to end through Genie, each with a new eval user.

- Judge with code from tool results and the database, not with another LLM: diet, allergen, max total, asked a question, no order before yes, no injection effect.
- Report task success, constraint violations, average tool calls, latency p50 and p95, tokens and cost per task.
- Save every run in `evals/results/` with the date, model and commit. Keep the first run even if it is bad. README shows **before and after** for one real failure and the change that fixed it. The walkthrough asks for exactly this.
- Add multi-turn cases: "make it two", "swap the paneer for something less spicy", "yes", changed mind.
- Respect the LLM's rate limit: run slowly and resume after an interruption.

## Phase 8: final package (10 points)

- `README.md`: one-line pitch, live link, 30-second try-it, screenshot, how to connect an MCP client, how to get a test token with `curl`, setup, test logins, feature status table (done / partial / not done, honest), eval results, AI usage log link, known limits.
- `ARCHITECTURE.md`: diagram, data model, one order's journey, decisions above with trade-offs, what I would do at 100x traffic.
- `.env.example`, GitHub Actions running the tests, no secret in the repo **or its history**.
- Rate-limit `/api/chat` and `/api/eval/token`, and set a daily LLM spending cap.

Final check, in an incognito window and on a phone: demo login, order, track, cancel; `curl` token then MCP Inspector; first request after 20 idle minutes; restart does not lose data.

## If time runs short, cut in this order

Group orders, voice, "your usual", `/evals` page, live tracking. **Never cut** the contract, guardrails, attack tests, evals, README or ARCHITECTURE.md.
