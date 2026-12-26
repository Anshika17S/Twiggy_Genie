"""Internal Streamable HTTP client calling our own /mcp endpoint with the user's bearer token."""

import asyncio
import json
from typing import Any

import httpx2

from .config import get_internal_mcp_host_header, get_internal_mcp_url

MCP_REQUEST_TIMEOUT_SECONDS = 15.0


class MCPClientError(RuntimeError):
    """Readable error from internal /mcp calls (never contains secrets/tokens)."""


def _parse_mcp_response(resp: httpx2.Response) -> dict[str, Any]:
    ctype = resp.headers.get("content-type", "")
    text = resp.text
    if "text/event-stream" in ctype:
        data_lines = [
            line[5:].strip() for line in text.splitlines() if line.startswith("data:")
        ]
        if not data_lines:
            raise MCPClientError("Empty SSE response from MCP server.")
        return json.loads(data_lines[-1])
    return resp.json()


class InternalMCPClient:
    """Calls /mcp (127.0.0.1:$PORT/mcp) using Host: localhost[:$PORT] and caller's bearer token."""

    def __init__(
        self,
        bearer_token: str,
        *,
        mcp_url: str | None = None,
        transport: httpx2.AsyncBaseTransport | None = None,
        timeout: float = MCP_REQUEST_TIMEOUT_SECONDS,
    ) -> None:
        self._bearer_token = bearer_token
        self._mcp_url = mcp_url or get_internal_mcp_url()
        self._host_header = get_internal_mcp_host_header(self._mcp_url)
        self._transport = transport
        self._timeout = timeout
        self._req_id = 0

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    async def _rpc(
        self,
        client: httpx2.AsyncClient,
        method: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        headers = {
            "Host": self._host_header,
            "Authorization": f"Bearer {self._bearer_token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        payload: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": method,
        }
        if params is not None:
            payload["params"] = params

        try:
            resp = await asyncio.wait_for(
                client.post(
                    self._mcp_url,
                    headers=headers,
                    json=payload,
                    follow_redirects=False,
                    timeout=self._timeout,
                ),
                timeout=self._timeout,
            )
        except asyncio.TimeoutError:
            raise MCPClientError("MCP server request timed out.") from None
        except httpx2.HTTPError:
            raise MCPClientError("Could not reach internal MCP server.") from None

        if resp.status_code == 401:
            raise MCPClientError("Authentication failed when calling MCP server.")
        if resp.status_code != 200:
            raise MCPClientError(
                f"MCP server returned HTTP {resp.status_code}."
            )

        body = _parse_mcp_response(resp)
        if "error" in body and body["error"]:
            msg = body["error"].get("message", "Unknown MCP RPC error.")
            raise MCPClientError(str(msg))
        return body.get("result") or {}

    async def list_tools(self) -> list[dict[str, Any]]:
        async with httpx2.AsyncClient(
            transport=self._transport, timeout=self._timeout
        ) as client:
            result = await self._rpc(client, "tools/list")
            return list(result.get("tools") or [])

    async def call_tool(
        self, name: str, arguments: dict[str, Any] | None = None
    ) -> tuple[bool, dict[str, Any] | None, str | None]:
        """Return (ok, structured_data_or_none, error_message_or_none)."""
        async with httpx2.AsyncClient(
            transport=self._transport, timeout=self._timeout
        ) as client:
            result = await self._rpc(
                client,
                "tools/call",
                {"name": name, "arguments": arguments or {}},
            )
        is_error = bool(result.get("isError"))
        if is_error:
            content = result.get("content") or []
            err_text = " ".join(
                str(c.get("text", "")) for c in content if c.get("type") == "text"
            ).strip()
            return False, None, err_text or f"Tool '{name}' failed."

        data = result.get("structuredContent")
        if data is None:
            content = result.get("content") or []
            if content and content[0].get("type") == "text":
                try:
                    data = json.loads(content[0]["text"])
                except json.JSONDecodeError:
                    data = {"text": content[0]["text"]}
            else:
                data = {}
        return True, data, None


def mcp_tools_to_openai_tools(
    mcp_tools: list[dict[str, Any]], *, exclude: set[str] | None = None
) -> list[dict[str, Any]]:
    """Convert MCP tool definitions to OpenAI function-calling schema."""
    blocked = exclude or set()
    specs: list[dict[str, Any]] = []
    for tool in mcp_tools:
        name = tool.get("name", "")
        if not name or name in blocked:
            continue
        schema = tool.get("inputSchema") or {"type": "object", "properties": {}}
        specs.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": tool.get("description", ""),
                    "parameters": schema,
                },
            }
        )
    return specs
