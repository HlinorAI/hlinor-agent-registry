"""Synthetic stdio server. No mailbox, network or credentials."""

import asyncio
import sys
from pathlib import Path

from hlinor_registry import (
    CustomToolDescriptor,
    PolicyChecker,
    ToolGovernance,
    load_tool_contract,
)
from hlinor_registry.integrations.custom import export_custom_tool_contract
from hlinor_registry.integrations.mcp import create_mcp_server, serve_stdio


def update_draft(mailbox: int, draft: str) -> dict[str, object]:
    """Simulate editing a synthetic draft."""
    return {"mailbox": mailbox, "draft": draft}


def send_external_email(mailbox: int, draft: str) -> str:
    """Simulate a protected send."""
    return "simulation only"


def build_server(bundle: str):
    tools = {"update_draft": update_draft, "send_external_email": send_external_email}
    schema = {
        "type": "object",
        "properties": {
            "mailbox": {"type": "integer", "minimum": 1},
            "draft": {"type": "string", "pattern": "^[a-z0-9]+$", "maxLength": 32},
        },
        "required": ["mailbox", "draft"],
        "additionalProperties": False,
    }
    observed = export_custom_tool_contract(
        [CustomToolDescriptor(fn, schema) for fn in tools.values()],
        contract_id="mcp-demo",
        name="MCP demo",
        description="Synthetic draft actions.",
        version="1.0.0",
        owner="Examples",
        governance={
            name: ToolGovernance(False, False, False, ("mailbox/*",), (effect,))
            for name, effect in (
                ("update_draft", "database_write"),
                ("send_external_email", "message_send"),
            )
        },
    )
    return create_mcp_server(
        load_tool_contract(Path(__file__).with_name("mcp-tools.yaml")),
        observed,
        tools,
        agent_id="agent_mail_reader",
        checker=PolicyChecker(bundle),
        resources={name: draft_resource for name in tools},
    )


def draft_resource(args):
    return f"mailbox/{args['mailbox']}/draft/{args['draft']}"


if __name__ == "__main__":
    asyncio.run(serve_stdio(build_server(sys.argv[1])))
