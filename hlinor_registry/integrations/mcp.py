"""Local MCP SDK adapter for explicitly bound synchronous tools."""

from __future__ import annotations

import inspect
import json
from collections.abc import Callable, Mapping
from typing import Any

from mcp import MCPError, stdio_server, types
from mcp.server import Server

from ..decision import GovernanceDeniedError
from ..execution_receipts import ReceiptSink
from ..policy_checker import PolicyChecker
from ..runtime_binding import (
    ArgumentValidationError,
    BoundToolRegistry,
    ContractBindingError,
    _thaw,
)
from ._gate import DecisionSink

ResourceResolver = Callable[[Mapping[str, Any]], str]


def _check_schema(value: object) -> None:
    # No external resolution or dialect switching in the local profile.
    if isinstance(value, dict):
        if value.keys() & {"$ref", "$dynamicRef", "$recursiveRef", "$vocabulary"}:
            raise ContractBindingError("MCP_SCHEMA_UNSUPPORTED", "Inline schemas only")
        if (
            value.get("$schema", "https://json-schema.org/draft/2020-12/schema")
            != "https://json-schema.org/draft/2020-12/schema"
        ):
            raise ContractBindingError(
                "MCP_SCHEMA_UNSUPPORTED", "Draft 2020-12 required"
            )
        for item in value.values():
            _check_schema(item)
    elif isinstance(value, list):
        for item in value:
            _check_schema(item)


def create_mcp_server(
    reviewed_contract: Mapping[str, Any],
    observed_contract: Mapping[str, Any],
    runtime_tools: Mapping[str, Callable[..., Any]],
    *,
    agent_id: str,
    checker: PolicyChecker,
    resources: Mapping[str, ResourceResolver] | None = None,
    decision_sink: DecisionSink | None = None,
    receipt_sink: ReceiptSink | None = None,
) -> Server[Any]:
    """Bind the entire catalog once. Only tool names and inputs come from MCP."""
    registry = BoundToolRegistry.bind(
        reviewed_contract, observed_contract, dict(runtime_tools)
    )
    resolvers = dict(resources or {})
    scoped = {name for name, tool in registry.tools.items() if tool.resource_patterns}
    if set(resolvers) != scoped or not all(callable(f) for f in resolvers.values()):
        raise ContractBindingError(
            "MCP_RESOURCE_CONFIG", "Provide exactly one resolver per scoped tool"
        )
    catalog = []
    for descriptor in reviewed_contract["tools"]:
        tool = registry.get(descriptor["id"])
        target = tool.target
        if any(
            check(fn)
            for fn in (target, type(target).__call__)
            for check in (
                inspect.iscoroutinefunction,
                inspect.isgeneratorfunction,
                inspect.isasyncgenfunction,
            )
        ):
            raise ContractBindingError(
                "MCP_TARGET_UNSUPPORTED", "Synchronous tools only"
            )
        schema = _thaw(tool.input_schema)
        _check_schema(schema)
        if (
            not isinstance(schema, dict)
            or schema.get("additionalProperties") is not False
        ):
            raise ContractBindingError(
                "MCP_SCHEMA_UNSUPPORTED", "Closed input object required"
            )
        catalog.append(
            types.Tool(
                name=tool.tool_id,
                description=descriptor["description"],
                input_schema=schema,
            )
        )

    async def list_tools(ctx: Any, params: Any) -> types.ListToolsResult:
        return types.ListToolsResult(tools=[t.model_copy(deep=True) for t in catalog])

    async def call_tool(
        ctx: Any, params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        if params.name not in registry.tools:
            raise MCPError(-32602, "Unknown tool")
        try:
            result = registry.invoke(
                params.name,
                checker,
                agent_id=agent_id,
                resource_from_arguments=resolvers.get(params.name),
                kwargs=params.arguments or {},
                decision_sink=decision_sink,
                receipt_sink=receipt_sink,
            )
            text = (
                result
                if isinstance(result, str)
                else json.dumps(result, allow_nan=False)
            )
            return types.CallToolResult(content=[types.TextContent(text=text)])
        except ArgumentValidationError:
            message = "INVALID_ARGUMENTS"
        except GovernanceDeniedError:
            message = "POLICY_DENIED"
        except Exception:  # noqa: BLE001 - never expose host exceptions over MCP
            # Even post-dispatch receipt/encoding failures must never trigger retries.
            message = "TOOL_CALL_FAILED"
        return types.CallToolResult(
            is_error=True, content=[types.TextContent(text=message)]
        )

    return Server("hlinor-registry", on_list_tools=list_tools, on_call_tool=call_tool)


async def serve_stdio(server: Server[Any]) -> None:
    """Serve a single SDK connection. Reserve stdout for MCP frames."""
    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())
