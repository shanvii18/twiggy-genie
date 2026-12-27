# MCP Inspector against the live server

Run on 27 Dec 2026 with `npx @modelcontextprotocol/inspector --cli` against
`https://twiggy-genie-rtmg.onrender.com/mcp`, using a fresh token from `POST /api/eval/token`
(`veg`, no peanut, Bengaluru, budget 500). The token is not recorded here.

| Call | Result |
|---|---|
| `tools/list` | `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order` |
| `add_to_cart` `dish_id=D0001` | Mysore Masala Dosa, Chaat Hub 1, total 343, 38 min |
| `preview_order` | receipt: vegetarian, no peanut, open, 343 of 500, about 38 min, all true; a `confirmation_id` and `expires_at` |
| `place_order` `confirmation_id=made-up` | `isError`, `CONFIRMATION_INVALID`, next step: preview again |
| request without a token | HTTP 401 |

Claude Desktop and Cursor themselves have not been tried.
