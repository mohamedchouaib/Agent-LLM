"""Generic MCP client for communicating with MCP servers."""
import json
from pathlib import Path
from typing import Any, Optional
import httpx

from ..config import MCP_TIMEOUT


class McpClient:
    """Generic MCP client that communicates with MCP servers."""

    def __init__(
        self,
        server_name: str,
        server_url: str,
        toolmap_path: Optional[Path] = None,
        auth_headers: Optional[dict[str, str]] = None,
    ):
        self.server_name = server_name
        self.server_url = server_url.rstrip("/")
        self.toolmap_path = toolmap_path
        self.auth_headers = auth_headers or {}
        self.client = httpx.Client(
            timeout=MCP_TIMEOUT,
            headers=self.auth_headers,
        )
        self._tools_cache: Optional[list[dict]] = None
        self._toolmap: dict[str, str] = {}
        self._mcp_session_id: Optional[str] = None
        self._mcp_initialized = False
        self._request_id = 0
        
        if toolmap_path and toolmap_path.exists():
            self._load_toolmap()

    def _load_toolmap(self) -> None:
        """Load tool mapping from JSON file."""
        if self.toolmap_path and self.toolmap_path.exists():
            try:
                self._toolmap = json.loads(self.toolmap_path.read_text())
            except Exception:
                self._toolmap = {}

    def save_toolmap(self, mapping: dict[str, str]) -> None:
        """Save tool mapping to JSON file."""
        self._toolmap = mapping
        if self.toolmap_path:
            self.toolmap_path.parent.mkdir(parents=True, exist_ok=True)
            self.toolmap_path.write_text(json.dumps(mapping, indent=2))

    def get_toolmap(self) -> dict[str, str]:
        """Get current tool mapping."""
        return self._toolmap.copy()

    def list_tools(self, force_refresh: bool = False) -> list[dict]:
        """
        List available tools from the MCP server.
        Returns list of tool definitions with name, description, inputSchema.
        """
        if self._tools_cache is not None and not force_refresh:
            return self._tools_cache

        try:
            # Standard MCP tools/list endpoint
            response = self.client.post(
                f"{self.server_url}/tools/list",
                json={}
            )
            response.raise_for_status()
            data = response.json()
            self._tools_cache = data.get("tools", [])
        except httpx.HTTPError:
            # Try alternative endpoint formats
            try:
                response = self.client.get(f"{self.server_url}/tools")
                response.raise_for_status()
                data = response.json()
                self._tools_cache = data.get("tools", data) if isinstance(data, dict) else data
            except Exception:
                # Fallback to MCP streamable HTTP protocol
                self._tools_cache = self._list_tools_via_mcp()
        
        return self._tools_cache or []

    def _next_id(self) -> int:
        """Get next JSON-RPC request id."""
        self._request_id += 1
        return self._request_id

    def _mcp_headers(self) -> dict[str, str]:
        """Headers required by MCP streamable HTTP transport."""
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        if self._mcp_session_id:
            headers["mcp-session-id"] = self._mcp_session_id
        return headers

    def _parse_mcp_response(self, response: httpx.Response) -> dict[str, Any]:
        """
        Parse MCP streamable HTTP response.
        Supports both JSON and Server-Sent Events payloads.
        """
        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type and "text/event-stream" not in content_type:
            return response.json()

        text = response.text
        data_payloads: list[str] = []
        current_data_lines: list[str] = []
        for line in text.splitlines():
            if line.startswith("data: "):
                current_data_lines.append(line[6:])
            elif line == "" and current_data_lines:
                data_payloads.append("\n".join(current_data_lines))
                current_data_lines = []
        if current_data_lines:
            data_payloads.append("\n".join(current_data_lines))

        # Use last JSON payload in the stream.
        for payload in reversed(data_payloads):
            try:
                return json.loads(payload)
            except json.JSONDecodeError:
                continue
        raise ValueError("Unable to parse MCP stream response")

    def _mcp_request(
        self,
        method: str,
        params: Optional[dict[str, Any]] = None,
        notification: bool = False,
    ) -> dict[str, Any]:
        """Make a JSON-RPC request to MCP /mcp endpoint."""
        payload: dict[str, Any] = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params or {},
        }
        if not notification:
            payload["id"] = self._next_id()

        response = self.client.post(
            f"{self.server_url}/mcp",
            json=payload,
            headers=self._mcp_headers(),
        )
        if "mcp-session-id" in response.headers:
            self._mcp_session_id = response.headers["mcp-session-id"]
        response.raise_for_status()
        if notification:
            return {}
        return self._parse_mcp_response(response)

    def _ensure_mcp_initialized(self) -> bool:
        """Initialize MCP streamable HTTP session."""
        if self._mcp_initialized:
            return True
        try:
            init = self._mcp_request(
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {
                        "name": "mvp-agents",
                        "version": "0.1.0",
                    },
                },
            )
            if "error" in init:
                return False
            self._mcp_request("notifications/initialized", {}, notification=True)
            self._mcp_initialized = True
            return True
        except Exception:
            return False

    def _list_tools_via_mcp(self) -> list[dict]:
        """List tools via MCP streamable HTTP protocol."""
        try:
            if not self._ensure_mcp_initialized():
                return []
            result = self._mcp_request("tools/list", {})
            if "error" in result:
                return []
            return result.get("result", {}).get("tools", [])
        except Exception:
            return []

    def _normalize_tool_result(self, result: dict[str, Any]) -> dict[str, Any]:
        """Normalize MCP tools/call result for adapter consumers."""
        parsed = result.get("result", result)
        if not isinstance(parsed, dict):
            return {"result": parsed}

        content = parsed.get("content")
        if isinstance(content, list):
            text_chunks = [c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text"]
            if len(text_chunks) == 1:
                text = text_chunks[0].strip()
                if (text.startswith("{") and text.endswith("}")) or (text.startswith("[") and text.endswith("]")):
                    try:
                        return json.loads(text)
                    except json.JSONDecodeError:
                        pass
            return {
                "content": text_chunks,
                "isError": bool(parsed.get("isError", False)),
            }
        return parsed

    def call(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """
        Call a tool on the MCP server.
        Returns the tool result.
        """
        try:
            # Standard MCP tools/call endpoint
            response = self.client.post(
                f"{self.server_url}/tools/call",
                json={
                    "name": tool_name,
                    "arguments": arguments
                }
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            # Fallback to MCP streamable HTTP protocol.
            try:
                if not self._ensure_mcp_initialized():
                    return {"error": str(e), "success": False}
                result = self._mcp_request(
                    "tools/call",
                    {
                        "name": tool_name,
                        "arguments": arguments,
                    },
                )
                if "error" in result:
                    err = result["error"]
                    msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
                    return {"error": msg, "success": False}
                normalized = self._normalize_tool_result(result)
                if isinstance(normalized, dict) and normalized.get("isError"):
                    return {"error": normalized.get("content", ["Tool call failed"])[0], "success": False}
                return normalized
            except Exception:
                return {"error": str(e), "success": False}

    def call_logical(self, logical_op: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """
        Call a tool using logical operation name (mapped to actual tool name).
        """
        actual_tool = self._toolmap.get(logical_op)
        if not actual_tool:
            return {"error": f"No mapping for logical operation: {logical_op}", "success": False}
        return self.call(actual_tool, arguments)

    def get_unmapped_ops(self, required_ops: list[str]) -> list[str]:
        """Get list of required logical ops that are not mapped."""
        return [op for op in required_ops if op not in self._toolmap]

    def check_health(self) -> bool:
        """Check if MCP server is reachable."""
        try:
            # Prefer actionable health: server is up and we can discover tools.
            tools = self.list_tools(force_refresh=True)
            return len(tools) > 0
        except Exception:
            return False

    def close(self) -> None:
        """Close the HTTP client."""
        self.client.close()
