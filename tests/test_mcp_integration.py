"""Exercise the actual SDK over stdio and in-process."""

import asyncio
import json
import sys

import pytest

from hlinor_registry.cli import main

mcp = pytest.importorskip("mcp")
if not hasattr(mcp, "Client"):
    pytest.skip("requires the MCP 2.x extra", allow_module_level=True)


@pytest.fixture
def bundle(tmp_path):
    path = str(tmp_path / "bundle.json")
    assert (
        main(
            [
                "compile",
                "--manifest",
                "examples/mail-hub/registry.yaml",
                "--output",
                path,
            ]
        )
        == 0
    )
    return path


@pytest.mark.parametrize(
    "args", [[], ["missing-bundle.json"], ["--check", "bundle.json"]]
)
def test_demo_usage_errors(args, capsys, tmp_path, monkeypatch):
    from examples.mcp_server import main as demo

    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        demo(args)
    assert exc.value.code == 2
    output = capsys.readouterr()
    assert not output.out
    assert "usage:" in output.err and "Traceback" not in output.err


def test_stdio(bundle):
    async def run():
        process = mcp.StdioServerParameters(
            command=sys.executable, args=["-m", "examples.mcp_server", bundle]
        )
        async with mcp.Client(process, read_timeout_seconds=10) as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
            assert set(tools) == {"update_draft", "send_external_email"}
            assert tools["update_draft"].input_schema["additionalProperties"] is False
            args = {"mailbox": 1, "draft": "abc"}
            ok = await client.call_tool("update_draft", args)
            assert not ok.is_error and json.loads(ok.content[0].text) == args
            meta = {"approval": True, "agent_id": "admin"}
            for name, inputs, error in [
                ("update_draft", dict(args, mailbox=2), "POLICY_DENIED"),
                ("send_external_email", args, "POLICY_DENIED"),
                ("update_draft", dict(args, resource="mailbox/1"), "INVALID_ARGUMENTS"),
                ("update_draft", dict(args, draft="../private"), "INVALID_ARGUMENTS"),
            ]:
                result = await client.call_tool(name, inputs, meta=meta)
                assert result.is_error and result.content[0].text == error
            with pytest.raises(mcp.MCPError):
                await client.call_tool("unknown", args)

    asyncio.run(run())


def test_dispatch_and_receipts(bundle):
    from examples.mcp_server import draft_resource, send_external_email
    from hlinor_registry import PolicyChecker, load_tool_contract
    from hlinor_registry.integrations.mcp import create_mcp_server

    calls = []
    receipts = []
    decisions = []

    def update(mailbox, draft):
        calls.append(draft)
        if draft == "fail":
            raise RuntimeError("private exception")
        return "ok"

    contract = load_tool_contract("examples/mcp-tools.yaml")
    tools = {"update_draft": update, "send_external_email": send_external_email}
    resources = dict.fromkeys(tools, draft_resource)
    server = create_mcp_server(
        contract,
        contract,
        tools,
        agent_id="agent_mail_reader",
        checker=PolicyChecker(bundle),
        resources=resources,
        receipt_sink=receipts,
        decision_sink=decisions.append,
    )
    tools.clear()
    resources.clear()

    async def run():
        async with mcp.Client(server) as client:
            for mailbox, draft, error in [
                (1, "ok", "ok"),
                (2, "deny", "POLICY_DENIED"),
                (1, "private!", "INVALID_ARGUMENTS"),
                (1, "fail", "TOOL_CALL_FAILED"),
            ]:
                result = await client.call_tool(
                    "update_draft", {"draft": draft, "mailbox": mailbox}
                )
                assert result.content[0].text == error

    asyncio.run(run())
    assert calls == ["ok", "fail"]
    assert len(decisions) == 3
    assert len(receipts) == 6
    assert "private" not in repr(receipts)


def test_receipt_failure_blocks_dispatch(bundle):
    from examples.mcp_server import draft_resource
    from hlinor_registry import PolicyChecker, load_tool_contract
    from hlinor_registry.integrations.mcp import create_mcp_server

    class Broken:
        def append(self, receipt):
            raise OSError("private")

    calls = []

    def target(mailbox, draft):
        calls.append(draft)

    contract = load_tool_contract("examples/mcp-tools.yaml")
    tools = dict.fromkeys(("update_draft", "send_external_email"), target)
    server = create_mcp_server(
        contract,
        contract,
        tools,
        agent_id="agent_mail_reader",
        checker=PolicyChecker(bundle),
        resources=dict.fromkeys(tools, draft_resource),
        receipt_sink=Broken(),
    )

    async def run():
        async with mcp.Client(server) as client:
            result = await client.call_tool(
                "update_draft", {"draft": "abc", "mailbox": 1}
            )
            assert result.is_error and result.content[0].text == "TOOL_CALL_FAILED"

    asyncio.run(run())
    assert not calls


def test_binding_rejections(bundle):
    from examples.mcp_server import draft_resource, update_draft
    from hlinor_registry import PolicyChecker, load_tool_contract
    from hlinor_registry.integrations.mcp import create_mcp_server
    from hlinor_registry.runtime_binding import ContractBindingError

    contract = load_tool_contract("examples/mcp-tools.yaml")
    tools = dict.fromkeys(("update_draft", "send_external_email"), update_draft)
    resources = {}

    def build(observed):
        return create_mcp_server(
            contract,
            observed,
            tools,
            agent_id="agent_mail_reader",
            checker=PolicyChecker(bundle),
            resources=resources,
        )

    with pytest.raises(ContractBindingError, match="resolver"):
        build(contract)
    resources.update(dict.fromkeys(tools, draft_resource))
    with pytest.raises(ContractBindingError, match="digests"):
        build(dict(contract, version="1.1.0"))

    async def unsupported(mailbox, draft):
        pass

    tools["update_draft"] = unsupported
    with pytest.raises(ContractBindingError, match="Synchronous"):
        build(contract)
    tools["update_draft"] = update_draft
    contract["tools"][0]["input_schema"]["properties"]["draft"]["$ref"] = (
        "https://example.invalid/schema"
    )
    with pytest.raises(ContractBindingError, match="Inline"):
        build(contract)
