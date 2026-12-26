# AI usage log

## Phase 1: database, auth, profile, eval token

- **Who wrote the code:** TODO (the code was already committed before this log began)
- **AI did:** Claude Code explained the code in Hinglish and asked three questions.
- **What was checked:** the author answered the questions. The answer about `"nuts"` was wrong
  (it is saved as `peanut` and `tree_nut`; an unknown word such as `mustard` gets a 422), and the
  reason for the dummy hash in login was new (it keeps both login failures equally slow).
- **Changed or rejected:** TODO (fill in yourself)

## Phase 2: commerce (Claude Code)

- **AI wrote:** `app/services.py`, `app/shop.py`, `app/errors.py`, the new models and schemas,
  the error handler, and the tests in `test_search.py`, `test_cart.py`, `test_orders.py`.
- **AI choices to review:** closed restaurants appear in search only by name; dishes are
  re-checked at preview and place; an address change after preview voids the confirmation;
  an order advances one status every 25 seconds.
- **What I checked:** TODO (fill in yourself)
- **What I changed or rejected:** TODO (fill in yourself)

## Phase 3: MCP server (Claude Code)

- **AI wrote:** `app/mcp_server.py`, `app/mcp_client.py`, `tests/test_mcp.py`.
- **AI checked:** the installed `mcp` 2.4.1 signatures before using them.
- **What I checked:** TODO (fill in yourself)
- **What I changed or rejected:** TODO (fill in yourself)
