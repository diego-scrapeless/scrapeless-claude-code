"""Self-check: boot the Scrapeless MCP server, list its tools, call one.

Claude Code speaks MCP over stdio. This script speaks the same protocol
directly, so you can confirm the server works before wiring it into an agent —
and see the exact tool names the model will be offered.

    export SCRAPELESS_API_KEY=your_key
    python3 verify_mcp.py              # list tools only
    python3 verify_mcp.py --call       # also call scrape_markdown on example.com
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

SERVER_COMMAND = ["npx", "-y", "scrapeless-mcp-server"]
PROTOCOL_VERSION = "2024-11-05"
STARTUP_TIMEOUT_SECONDS = 120
OUTPUT = Path(__file__).resolve().parent / "results" / "tools.json"

SAMPLE_URL = "https://example.com"


def api_key() -> str:
    key = os.environ.get("SCRAPELESS_API_KEY") or os.environ.get("SCRAPELESS_KEY")
    if not key:
        raise SystemExit(
            "SCRAPELESS_API_KEY is not set. Get a key at "
            "https://app.scrapeless.com/passport/register and see .env.example"
        )
    return key


class McpClient:
    """Minimal stdio JSON-RPC client — enough to initialize, list, and call."""

    def __init__(self, key: str) -> None:
        env = dict(os.environ, SCRAPELESS_KEY=key, SCRAPELESS_API_KEY=key)
        self._process = subprocess.Popen(
            SERVER_COMMAND, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=env, text=True, bufsize=1,
        )
        self._responses: dict[int, dict[str, Any]] = {}
        self._done = threading.Event()
        threading.Thread(target=self._read_loop, daemon=True).start()

    def _read_loop(self) -> None:
        for line in self._process.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue  # servers may emit non-JSON banner lines
            if "id" in message:
                self._responses[message["id"]] = message
                self._done.set()

    def request(self, request_id: int, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}}
        self._process.stdin.write(json.dumps(payload) + "\n")
        self._process.stdin.flush()

        waited = 0.0
        while request_id not in self._responses and waited < STARTUP_TIMEOUT_SECONDS:
            self._done.wait(timeout=1.0)
            self._done.clear()
            waited += 1.0

        if request_id not in self._responses:
            stderr = "".join(self._process.stderr.readlines()[-5:])
            raise SystemExit(f"No response to {method} within {STARTUP_TIMEOUT_SECONDS}s.\nstderr: {stderr[:500]}")

        message = self._responses[request_id]
        if "error" in message:
            raise SystemExit(f"{method} failed: {message['error']}")
        return message["result"]

    def notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        payload = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        self._process.stdin.write(json.dumps(payload) + "\n")
        self._process.stdin.flush()

    def close(self) -> None:
        self._process.terminate()
        try:
            self._process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self._process.kill()


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify the Scrapeless MCP server.")
    parser.add_argument("--call", action="store_true", help=f"Also call scrape_markdown on {SAMPLE_URL}")
    args = parser.parse_args()

    client = McpClient(api_key())
    try:
        info = client.request(1, "initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "verify-mcp", "version": "1.0.0"},
        })
        client.notify("notifications/initialized")

        server = info.get("serverInfo", {})
        print(f"server: {server.get('name', '?')} {server.get('version', '?')}")

        tools = client.request(2, "tools/list")["tools"]
        print(f"tools : {len(tools)}\n")
        for tool in tools:
            summary = (tool.get("description") or "").split("\n")[0][:88]
            print(f"  {tool['name']:22} {summary}")

        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(json.dumps({
            "server": server,
            "tool_count": len(tools),
            "tools": [{"name": t["name"], "description": t.get("description", ""),
                       "input_schema": t.get("inputSchema", {})} for t in tools],
        }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\nwrote {OUTPUT.parent.name}/{OUTPUT.name}")

        if args.call:
            print(f"\ncalling scrape_markdown on {SAMPLE_URL} ...")
            result = client.request(3, "tools/call", {"name": "scrape_markdown", "arguments": {"url": SAMPLE_URL}})
            text = "".join(block.get("text", "") for block in result.get("content", []))
            print(f"returned {len(text)} characters of markdown")
            print("---")
            print(text[:300])

        return 0 if tools else 1
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
