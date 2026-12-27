# AI usage log

## Phase 1: database, auth, profile, eval token

- **Who wrote the code:** not recorded here; the code was committed before this log began.
- **AI did:** Claude Code explained the code in Hinglish and asked three questions.
- **What was checked:** the author answered the questions. The answer about `"nuts"` was wrong
  (it is saved as `peanut` and `tree_nut`; an unknown word such as `mustard` gets a 422), and the
  reason for the dummy hash in login was new (it keeps both login failures equally slow).
- **Changed or rejected:** nothing recorded at the time.

## Phase 2: commerce (Claude Code)

- **AI wrote:** `app/services.py`, `app/shop.py`, `app/errors.py`, the new models and schemas,
  the error handler, and the tests in `test_search.py`, `test_cart.py`, `test_orders.py`.
- **AI choices to review:** closed restaurants appear in search only by name; dishes are
  re-checked at preview and place; an address change after preview voids the confirmation;
  an order advances one status every 25 seconds.
- **What I checked:** nothing recorded at the time.
- **What I changed or rejected:** nothing recorded at the time.

## Phase 3: MCP server (Claude Code)

- **AI wrote:** `app/mcp_server.py`, `app/mcp_client.py`, `tests/test_mcp.py`.
- **AI checked:** the installed `mcp` 2.4.1 signatures before using them.
- **What I checked:** nothing recorded at the time.
- **What I changed or rejected:** nothing recorded at the time.

## Phase 4: guardrails, hardening, deploy files (Claude Code)

- **AI wrote:** `tests/test_guardrails.py`, `app/middleware.py`, search reasons and closest-safe
  options, `next_step` on errors, `render.yaml`, the CI workflow.
- **AI found in its own Phase 2 code and fixed:** two previews of one cart could become two
  orders if placed in parallel; two parallel adds of one dish could return a 500.
- **AI checked:** all tests on SQLite and on a local Postgres server.
- **What I checked:** nothing recorded at the time.
- **What I changed or rejected:** nothing recorded at the time.

## Phase 5 and 6: Genie, safety receipt, live tracking, web page (Claude Code)

- **AI wrote:** `app/genie/`, `static/`, `tests/test_agent.py`, the receipt in `services.py`.
- **AI checked:** the `google-genai` 3.12 request format against a local stand-in server;
  screenshots at 360px and 1280px. **No real model has been called yet.**
- **What I checked:** nothing recorded at the time.
- **What I changed or rejected:** nothing recorded at the time.

## Phase 7: eval runner and results page (Claude Code)

- **AI wrote:** `evals/`, `static/evals.*`, `tests/test_evals.py`.
- **AI found in its own judge and fixed:** the first version passed a rule-based bot on all 40
  intents (checks too weak), and treated every `confirm_before_order` case as a biryani request.
- **Real-model results:** none yet.
- **What I checked:** nothing recorded at the time.
- **What I changed or rejected:** nothing recorded at the time.

## Real-model runs and fixes (Claude Code)

- **AI did:** ran the 51 eval cases three times with Gemini, read the replies, and fixed what it found
  (see `WHAT_BROKE.md`). Changed the default model from `gemini-helium` to `gemini-3.5-flash-lite`
  after timing both.
- **Judge changed after results were seen:** it now counts "cannot" as saying no. Saved results were
  not rewritten.
- **What I checked:** nothing recorded at the time.

## Connect page, Attack Lab, blocked reasons, timeline, dish pictures (Claude Code)

- **AI wrote:** `app/attacks.py`, `app/genie/timeline.py`, the blocked-dish code in `services.py`,
  `static/connect.*`, `static/attacks.*`, `static/art/` (original SVGs drawn by code), and tests.
- **AI checked:** all tests; the Inspector and `mcp-remote` commands against a local server; every
  screen at 360px and 1440px with Playwright; one real-model turn.
- **What I checked:** nothing recorded at the time.
- **What I changed or rejected:** nothing recorded at the time.

## 27 Dec: delivery-app interface and multi-restaurant carts (Claude Code)

- **I asked for:** a delivery-app feel in a colour of its own, more features, the allergy question
  first, a new chat button, and ordering from several restaurants at once.
- **AI wrote:** `static/browse.js`, the new theme, multi-restaurant carts and order history in
  `services.py`, and tests. It kept one restaurant per cart for eval tokens because of the contract.

## 27 Dec, second redesign

- **AI wrote:** plum and mango theme, photo hero page, restaurant page with menu sections and ADD control,
  phone bottom bar, photo credits page.
- **Asked for by me:** a Zomato or Swiggy style app, the plum and mango palette, food photography, animation.
- **Left out on purpose:** payment, live map, delivery partner, reviews and coupons, because the project has
  no real data or service for them.

## 27 Dec, third design round

- **AI wrote:** new cloche logo, one-photograph hero, full-width marketplace after ORDER NOW, Ask Genie
  welcome screen and recommendation cards, new cart panel.
- **Changed or rejected by me:** rejected the floating round photos, the old logo and the plain chat screen.

## 27 Dec, fourth round

- **AI wrote:** changing-photo front page, search suggestions, close button on the profile, mood and
  surprise replies, and a rule that nothing is added for a visitor who has only asked.
- **Asked for by me:** the Zomato-style front page and search (from my screen recordings), no automatic
  adding, mood-based help, and that payment stays with the person.
- **Tests changed:** two tests expected a dish to be added when the visitor only asked. They now expect
  choices and an empty cart. Test tokens keep the old behaviour.

## 27 Dec, checking and fixing

- **What I checked:** used the live site on desktop and reported: the same photo on different dishes, a
  dish added to the cart without being chosen, every category showing the same three restaurants, the site
  not opening, and a missing close button on the profile.
- **AI did:** clicked through every feature on the live site with Playwright at 360px and 1366px, moved the
  mood and surprise replies from the page into the agent so chat allergies apply, ran MCP Inspector
  against the live server, added a scheduled ping to keep the free server awake, and reran the evals.
- **Asked for by me and not done:** 20 more restaurants per city. They would be invented data and could
  break tests that rely on the given dataset.


## 27 Dec, evening: photos, non-veg groups, plainer pages

- **AI wrote:** several credited photos per dish with no repeats on a screen, meat, egg and biryani groups, and
  new wording for the AI apps and Safety test pages.
- **Owner asked for:** no repeated dish photos, more non-veg choices, and pages a normal visitor understands.
- **Checked:** by AI, with the tests and a browser script on a local server. Owner's checks: not recorded.
