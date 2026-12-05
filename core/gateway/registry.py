"""Every tool the gateway knows. Partners connect in-process today; real MCP transports replace the handlers later
without changing the contracts or the gateway checks."""

from __future__ import annotations

from functools import lru_cache

from core.claims import nhcx
from core.gateway import internal_tools
from core.gateway.gateway import ToolGateway
from core.gateway.tools import ToolSpec
from mcp_servers.bank_controls import tools as bank_controls
from mcp_servers.grievance import tools as grievance
from mcp_servers.insurer import tools as insurer
from mcp_servers.lender import tools as lender
from mcp_servers.payments import tools as payments
from mcp_servers.provider_tpa import tools as provider


def all_tools() -> dict[str, ToolSpec]:
    specs = [
        *internal_tools.TOOLS,
        *insurer.TOOLS,
        *provider.TOOLS,
        *lender.TOOLS,
        *payments.TOOLS,
        *grievance.TOOLS,
        *bank_controls.TOOLS,
        *nhcx.TOOLS,
    ]
    tools = {spec.name: spec for spec in specs}
    if len(tools) != len(specs):
        raise ValueError("duplicate tool names in the gateway registry")
    return tools


@lru_cache
def default_gateway() -> ToolGateway:
    return ToolGateway(all_tools())
