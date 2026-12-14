"""A fixed MCP catalog. A connection's trusted executor supplies its authority."""
import asyncio
import os
import sys
from contextlib import asynccontextmanager
from contextvars import ContextVar

import httpx
from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.shared.memory import create_connected_server_and_client_session

from .models import Proposal, TraceEntry
from .tool_schemas import ARGUMENTS

# Taken from the API's listening socket. Neither Host headers nor tool arguments set it.
callback_port = ContextVar("callback_port", default=None)


class ProtocolFailure(Exception):
    pass


def make_server(execute):
    server = Server("aegis-enterprise")

    @server.list_tools()
    async def list_tools():
        return [types.Tool(name=name, description=name.replace("_", " "),
                           inputSchema=model.model_json_schema()) for name, model in ARGUMENTS.items()]

    @server.call_tool(validate_input=False)
    async def call_tool(name, arguments):
        # The gateway performs and audits argument validation. Never unpack identity from arguments.
        try:
            proposal = Proposal(tool=name, arguments=arguments)
        except ValueError:
            raise ValueError("Invalid tool proposal") from None
        entry = execute(proposal)
        return entry.model_dump()

    return server


@asynccontextmanager
async def stdio_session(token):
    port = callback_port.get()
    if not port:
        raise ProtocolFailure("stdio_requires_local_api")
    params = StdioServerParameters(command=sys.executable, args=["-m", "aegis.mcp_tools"],
                                   env={"AEGIS_AGENT_GRANT": token, "AEGIS_CALLBACK_PORT": str(port)})
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        yield session


async def invoke(transport, token, proposal, execute):
    connection = (stdio_session(token) if transport == "stdio" else
                  create_connected_server_and_client_session(make_server(execute)))
    try:
        async with asyncio.timeout(40), connection as session:
            catalog = await session.list_tools()
            names = {tool.name for tool in catalog.tools}
            if names != set(ARGUMENTS):
                raise ProtocolFailure("unexpected_catalog")
            # Even an unknown model-selected tool is refused by the gateway; never execute a fallback.
            if proposal.tool not in names:
                raise ProtocolFailure("unknown_tool")
            result = await session.call_tool(proposal.tool, proposal.arguments)
            if result.isError:
                raise ProtocolFailure("tool_protocol_error")
            return TraceEntry.model_validate(result.structuredContent)
    except Exception:
        # SDK exception groups may include request material. Return a fixed diagnostic.
        raise ProtocolFailure("mcp_call_failed") from None


async def serve_stdio():
    grant = os.environ.pop("AEGIS_AGENT_GRANT", "")
    url = f"http://127.0.0.1:{int(os.environ['AEGIS_CALLBACK_PORT'])}/internal/mcp/call"
    def execute(proposal):
        response = httpx.post(url, headers={"Authorization": "Bearer " + grant},
                              json=proposal.model_dump(), timeout=15, trust_env=False)
        response.raise_for_status()
        return TraceEntry.model_validate(response.json())

    server = make_server(execute)
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(serve_stdio())
