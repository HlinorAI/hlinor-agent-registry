# Governed MCP tools

## Local stdio server

Use a dedicated Python 3.11+ environment in this checkout. The optional
`mcp` extra uses the official [Python SDK](https://github.com/modelcontextprotocol/python-sdk)
2.x (tested with 2.4.0). Install it separately: CrewAI in the existing
`all` extra requires MCP 1.x. Core policy checks need neither SDK.

To test discovery and invocation without configuring a client:

```bash
python -m pip install -e ".[mcp]"
python -m examples.mcp_server --check
```

The check compiles the bundled policy into a temporary directory, starts
a separate server process, and exits after four checks. Expect
`4 MCP checks passed` and exit code 0. No bundle is left in the checkout.

To keep a bundle for your own client, choose an unused output path:

```bash
python -m hlinor_registry.cli compile --manifest examples/mail-hub/registry.yaml --output bundle.json
python -m examples.mcp_server bundle.json
```

The last command waits for an MCP client. For a stdio client, use the
environment's absolute Python executable, arguments
`["-m", "examples.mcp_server", "/absolute/path/to/bundle.json"]` and the
checkout root as the working directory. Alternatively, use absolute paths
to the script and bundle as shown below. Replace all paths with your own;
do not include `--check` when connecting a client.

```json
{
  "mcpServers": {
    "hlinor-demo": {
      "command": "/absolute/path/to/venv/bin/python",
      "args": ["/absolute/path/to/examples/mcp_server.py", "/absolute/path/to/bundle.json"]
    }
  }
}
```

Reserve stdout for protocol frames.
To exercise the client and server together, install `.[dev,mcp]` and run
`python -m pytest -q tests/test_mcp_integration.py`.

| Tool | Arguments | Expected outcome |
| --- | --- | --- |
| `update_draft` | `{"mailbox":1,"draft":"abc"}` | Echo the synthetic draft as JSON text |
| `update_draft` | `{"mailbox":2,"draft":"abc"}` | `POLICY_DENIED` |
| `send_external_email` | `{"mailbox":1,"draft":"abc"}` | `POLICY_DENIED` (approval missing) |
| `update_draft` | `{"mailbox":1,"draft":"abc","resource":"mailbox/1"}` | `INVALID_ARGUMENTS` |

No example reads mail or sends anything. To integrate your tools, follow
[the server example](../examples/mcp_server.py). Pass the separately reviewed
contract, a descriptor exported from the actual targets, and those same
callables to `create_mcp_server`. The host is trusted to supply the correct
targets, policy bundle, agent identity and pure resource resolvers. Contract
comparison cannot attest the code behind a callable.

- `tools/list` shows the bound catalog, not a promise of authorization.
  Use short synchronous tools, closed inline object schemas (Draft 2020-12)
  and text or JSON-compatible results. Calls run on the server event loop.
- `tools/call` validates arguments, derives each scoped resource from immutable
  normalized inputs, then checks the contract and policy before dispatch.
  Client metadata cannot set identity, policy signals or approvals. Actions
  requiring approval stay blocked. This is not a remote authenticated gateway.
- Supply `decision_sink` and `receipt_sink` for host-side evidence. The demo
  does not persist it. Return only client-safe results. A generic
  `TOOL_CALL_FAILED` or lost connection can occur **after** dispatch;
  reconcile the effect before retrying.

## Offline fixture

The public repository contains a narrow, protocol-neutral fixture for wiring a
governed Tool Contract to an MCP `tools/call` boundary:

```bash
python -m pytest tests/test_mcp_conformance.py -q
```

The fixture and validator cover the stable message shape without importing an
MCP SDK or opening a network connection:

- JSON-RPC `2.0`, request id, exact `tools/call` method, and explicit tool name;
- optional object arguments checked against a declared JSON Schema;
- optional `_meta` and task metadata preserved as opaque input;
- a successful `result` with content;
- a tool failure represented by `result.isError: true`;
- a protocol failure represented by a JSON-RPC `error` object;
- response id binding and rejection of mixed `result`/`error` responses.

The canonical synthetic fixture is
`examples/protocols/mcp-tools-call.yaml`. The public descriptor is
`registry/schema/mcp-tools-call.yaml`.

## Security boundary

Validation is necessary but does not authorize or execute anything. A
deployment must resolve `params.name` through its reviewed Tool Contract,
validate arguments, and pass the call through its governance gate before a
server-side effect. Text content, structured output, `_meta`, task metadata,
and extension members are data; they do not grant permission or approval.

Protocol-level failures such as malformed requests or an unknown tool belong
in the JSON-RPC `error` response. Failures produced by the tool itself belong
inside a valid `result` with `isError: true`, so the caller can distinguish a
transport/protocol problem from an execution outcome.

The offline fixture alone does not implement MCP
transport, tool discovery, authentication, authorization, hosted routing,
external workload attestation, or independent audit collection.
