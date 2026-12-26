"""A real MCP client for /mcp. Genie orders food only through this, never the database.

The requests go over HTTP inside the same process (no network port), so they pass
the same token check and the same tools as any outside client.
"""
from contextlib import asynccontextmanager

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from .config import PUBLIC_URL


@asynccontextmanager
async def mcp_session(app, token: str):
    async with httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=app),
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    ) as http:
        async with Client(streamable_http_client(f"{PUBLIC_URL}/mcp", http_client=http)) as client:
            yield client
