"""Call MCP tools from a normal (not async) test."""
from app.main import app
from app.mcp_client import mcp_session


def _run(client, token, action):
    async def run():
        async with mcp_session(app, token) as session:
            return await action(session)

    # client.portal is the event loop the app is already running in.
    return client.portal.call(run)


def list_tools(client, token):
    async def action(session):
        return (await session.list_tools()).tools

    return _run(client, token, action)


def call(client, token, name, expect_error=False, **arguments):
    async def action(session):
        return await session.call_tool(name, arguments)

    result = _run(client, token, action)
    assert result.is_error == expect_error, result.content
    return result.content[0].text if expect_error else result.structured_content
