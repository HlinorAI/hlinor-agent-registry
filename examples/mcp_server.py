"""Synthetic stdio server. No mailbox, network or credentials."""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from hlinor_registry import (
    CustomToolDescriptor,
    PolicyChecker,
    ToolGovernance,
    load_tool_contract,
)
from hlinor_registry.cli import main as registry_cli
from hlinor_registry.integrations.custom import export_custom_tool_contract


def update_draft(mailbox: int, draft: str) -> dict[str, object]:
    """Simulate editing a synthetic draft."""
    return {"mailbox": mailbox, "draft": draft}


def send_external_email(mailbox: int, draft: str) -> str:
    """Simulate a protected send."""
    return "simulation only"


def build_server(bundle: str):
    from hlinor_registry.integrations.mcp import create_mcp_server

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


async def check_server(bundle: str) -> None:
    from mcp import Client, StdioServerParameters

    process = StdioServerParameters(
        command=sys.executable, args=[str(Path(__file__).resolve()), bundle]
    )
    async with Client(process, read_timeout_seconds=10) as client:
        tools = (await client.list_tools()).tools
        if sorted(t.name for t in tools) != ["send_external_email", "update_draft"]:
            raise RuntimeError("Unexpected tool catalog")
        draft = {"mailbox": 1, "draft": "abc"}
        cases = [
            ("update_draft", draft, None),
            ("update_draft", dict(draft, mailbox=2), "POLICY_DENIED"),
            ("send_external_email", draft, "POLICY_DENIED"),
            ("update_draft", dict(draft, resource="mailbox/1"), "INVALID_ARGUMENTS"),
        ]
        for name, args, error in cases:
            result = await client.call_tool(name, args)
            if len(result.content) != 1 or bool(result.is_error) != (error is not None):
                raise RuntimeError(f"Unexpected result for {name}")
            text = result.content[0].text
            if error is not None and text != error:
                raise RuntimeError(f"Unexpected rejection for {name}")
            if error is None and json.loads(text) != draft:
                raise RuntimeError(f"Unexpected response for {name}")
            print(f"{name} mailbox/{args['mailbox']}: {error or 'ALLOWED'}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("bundle", nargs="?", help="Compiled policy bundle for stdio")
    mode.add_argument(
        "--check", action="store_true", help="Run four local MCP checks and exit"
    )
    args = parser.parse_args(argv)
    try:
        from hlinor_registry.integrations.mcp import serve_stdio
    except ImportError:
        parser.error(
            'Use Python 3.11+ and install the MCP extra: python -m pip install -e ".[mcp]"'
        )
    if args.check:
        with TemporaryDirectory() as folder:
            bundle = str(Path(folder) / "bundle.json")
            manifest = Path(__file__).resolve().parent / "mail-hub" / "registry.yaml"
            status = registry_cli(
                ["compile", "--manifest", str(manifest), "--output", bundle]
            )
            if status:
                return status
            asyncio.run(check_server(bundle))
        print("4 MCP checks passed")
        return 0
    try:
        server = build_server(args.bundle)
    except (OSError, ValueError, TypeError, RuntimeError) as exc:
        parser.error(f"Cannot load the demo contract or bundle ({type(exc).__name__})")
    asyncio.run(serve_stdio(server))
    return 0


if __name__ == "__main__":
    sys.exit(main())
