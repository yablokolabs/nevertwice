"""A small Meko client: MCP tools over HTTP (JSON-RPC, stateless), standard library only."""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request


def _token() -> str:
    tok = os.environ.get("MEKO_TOKEN")
    if tok:
        return tok
    return subprocess.check_output(["meko", "token"], text=True).strip()


class Meko:
    def __init__(self, url: str | None = None, token: str | None = None):
        self.url = (url or os.environ.get("MEKO_URL", "http://127.0.0.1:7777")).rstrip("/")
        self.token = token or _token()
        self._id = 0
        self.calls: list[dict] = []  # our own trace of every Meko call

    def tool(self, tool_name: str, **args):
        name = tool_name
        self._id += 1
        args = {k: v for k, v in args.items() if v is not None}
        for k in ("metadata", "filters", "messages"):
            if k in args and not isinstance(args[k], str):
                args[k] = json.dumps(args[k])
        body = json.dumps({"jsonrpc": "2.0", "id": self._id, "method": "tools/call",
                           "params": {"name": name, "arguments": args}}).encode()
        req = urllib.request.Request(self.url + "/mcp", data=body, method="POST", headers={
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        })
        t0 = time.perf_counter()
        with urllib.request.urlopen(req, timeout=120) as r:
            reply = json.loads(r.read())
        ms = (time.perf_counter() - t0) * 1000
        if "error" in reply:
            raise RuntimeError(f"{name}: {reply['error']}")
        text = reply["result"]["content"][0]["text"]
        try:
            out = json.loads(text)
        except json.JSONDecodeError:
            out = {"text": text}
        if isinstance(out, dict) and out.get("error"):
            raise RuntimeError(f"{name}: {out['error']}: {out.get('detail')}")
        self.calls.append({"tool": name, "ms": round(ms, 1), "agent": args.get("agent_id"),
                           "conversation": args.get("conversation_id")})
        return out

    # convenience wrappers -------------------------------------------------
    def create_datapack(self, name: str) -> str:
        # Meko wants every call tied to a conversation; setup calls use one in the default datapack.
        conv = self.tool("conversation_create", agent_id="nevertwice_setup", title="setup",
                         session_id="nevertwice_setup")["id"]
        return self.tool("datapack_create", conversation_id=conv, **{"name": name})["datapack_id"]

    def conversation(self, datapack: str, agent: str, title: str, metadata: dict) -> str:
        out = self.tool("conversation_create", datapack_id=datapack, agent_id=agent,
                        title=title, session_id=f"{agent}:{title}", metadata=metadata)
        return out["id"]

    def upload(self, datapack: str, conv: str, agent: str, path: str):
        out = self.tool("knowledgebase_upload_file", datapack_id=datapack, conversation_id=conv,
                        agent_id=agent, path=os.path.abspath(path))
        return out
