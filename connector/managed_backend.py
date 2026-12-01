"""Production backend: the rulebook stores and the latest briefing, over the Managed Agents API.

Used for real in this demo on 1 Dec 2026 (see recordings/managed/), with the endpoints and
headers of https://platform.claude.com/docs/en/managed-agents/memory and
https://platform.claude.com/docs/en/managed-agents/scheduled-deployments, read that day:

Memory stores (header anthropic-beta: agent-memory-2026-07-22 only):
- POST   /v1/memory_stores/{store}/memories                {"path", "content"}  create, never overwrites (409)
- GET    /v1/memory_stores/{store}/memories?path_prefix=&view=full&page=  list, 20 items a page, cursor next_page
- POST   /v1/memory_stores/{store}/memories/{memory_id}    update, optional content_sha256 precondition
- DELETE /v1/memory_stores/{store}/memories/{memory_id}

Briefings (header anthropic-beta: managed-agents-2026-04-01):
- GET /v1/deployment_runs?deployment_id=   each trigger of the schedule (or a manual run) and its session_id
- GET /v1/deployment_runs/{id}
- GET /v1/sessions/{id}/events             the agent's final agent.message holds the briefing JSON

Swap them in with connector/server.py --managed (environment variables listed there).
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

from agent.validator import extract_json
from rulebook.store import Conflict, NotFound

API = "https://api.anthropic.com"
VERSION = "2026-10-21"
MEMORY_BETA = "agent-memory-2026-07-22"
AGENTS_BETA = "managed-agents-2026-04-01"
MAX_PAGES = 500  # 500 pages of 20 = 10,000 memories, the documented store limit


class _Api:
    def __init__(self, beta: str, api_key: str | None = None, opener=None):
        self.beta = beta
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self.opener = opener or urllib.request.urlopen
        self.calls = 0

    def req(self, method: str, path: str, body: dict | None = None, query: dict | None = None):
        url = f"{API}{path}"
        if query:
            url += "?" + urllib.parse.urlencode({k: v for k, v in query.items() if v is not None})
        req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None)
        req.add_header("anthropic-version", VERSION)
        req.add_header("anthropic-beta", self.beta)
        req.add_header("content-type", "application/json")
        req.add_header("x-api-key", self.api_key)
        self.calls += 1
        try:
            with self.opener(req) as r:
                raw = r.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise NotFound(path)
            if e.code in (409, 412):
                raise Conflict(e.read().decode(errors="replace"))
            raise

    def pages(self, path: str, query: dict):
        """Every item of a paginated list, following next_page until it is null."""
        page = None
        for _ in range(MAX_PAGES):
            out = self.req("GET", path, query={**query, "page": page})
            yield from out.get("data") or []
            page = out.get("next_page")
            if not page:
                return
        raise RuntimeError(f"more than {MAX_PAGES} pages at {path}")


class ManagedMemoryStore:
    read_only = False

    def __init__(self, store_id: str, api_key: str | None = None, opener=None):
        self.store_id = store_id
        self.api = _Api(MEMORY_BETA, api_key, opener)
        self.base = f"/v1/memory_stores/{store_id}/memories"

    def _items(self, path_prefix: str) -> list[dict]:
        # view=full returns the content with each item, so a list is one call per 20 memories.
        return [m for m in self.api.pages(self.base, {"path_prefix": path_prefix, "view": "full"})
                if m.get("type") == "memory"]

    def _find(self, path: str) -> dict:
        folder = path.rsplit("/", 1)[0] + "/"
        for item in self._items(folder):
            if item.get("path") == path:
                return item
        raise NotFound(path)

    def get(self, path: str) -> dict:
        m = self._find(path)
        if m.get("content") is None:
            m = self.api.req("GET", f"{self.base}/{m['id']}")
        return {"path": m["path"], "content": m["content"], "content_sha256": m["content_sha256"]}

    def list(self, path_prefix: str = "/") -> list[dict]:
        out = []
        for m in self._items(path_prefix):
            if m.get("content") is None:
                m = self.api.req("GET", f"{self.base}/{m['id']}")
            out.append({"path": m["path"], "content": m["content"], "content_sha256": m["content_sha256"]})
        return out

    def create(self, path: str, content: str, actor: str) -> dict:
        # actor is kept inside the rule text (author_declared, identified_by); the API
        # attributes the version to the API key that made the call. Create never
        # overwrites: an occupied path comes back as 409, which becomes Conflict.
        return self.api.req("POST", self.base, {"path": path, "content": content})

    def update(self, path: str, content: str, actor: str, precondition_sha256: str | None = None) -> dict:
        body = {"content": content}
        if precondition_sha256:
            body["precondition"] = {"type": "content_sha256", "content_sha256": precondition_sha256}
        return self.api.req("POST", f"{self.base}/{self._find(path)['id']}", body)

    def delete(self, path: str, actor: str, note: str = "") -> None:
        self.api.req("DELETE", f"{self.base}/{self._find(path)['id']}")


class ManagedRuns:
    """Briefings written by a scheduled deployment, read back through the API.

    run_id is the deployment run id (drun_...). deployments maps each deployment id to the
    agent and brand it briefs, e.g. {"depl_01...": {"agent": "morning-briefing", "brand": "ostra-linen"}}.
    """

    def __init__(self, deployments: dict, api_key: str | None = None, opener=None):
        self.deployments = deployments
        self.api = _Api(AGENTS_BETA, api_key, opener)

    def _briefing(self, run: dict) -> dict | None:
        """The briefing JSON from the session's last agent.message, or None if there is none."""
        sid = run.get("session_id")
        if not sid or run.get("error"):
            return None
        last = None
        for ev in self.api.pages(f"/v1/sessions/{sid}/events", {"limit": 1000}):
            if ev.get("type") == "agent.message":
                last = ev
        if last is None:
            return None
        text = "".join(b.get("text", "") for b in last.get("content") or [] if b.get("type") == "text")
        try:
            out = extract_json(text)
        except (ValueError, json.JSONDecodeError):
            return None
        if not isinstance(out, dict) or not isinstance(out.get("recommendation"), dict):
            return None
        return {"out": out, "finished_at": last.get("processed_at") or run.get("created_at"), "session_id": sid}

    def meta(self, run_id: str) -> dict | None:
        if not run_id or not run_id.startswith("drun_"):
            return None
        try:
            run = self.api.req("GET", f"/v1/deployment_runs/{urllib.parse.quote(run_id)}")
        except NotFound:
            return None
        scope = self.deployments.get(run.get("deployment_id"))
        if not scope:
            return None
        return {"run_id": run_id, **scope, "session_id": run.get("session_id")}

    def latest(self, agent: str | None, brand: str | None) -> dict:
        for depl, scope in self.deployments.items():
            if (agent and scope["agent"] != agent) or (brand and scope["brand"] != brand):
                continue
            runs = sorted(self.api.pages("/v1/deployment_runs", {"deployment_id": depl}),
                          key=lambda r: r.get("created_at", ""), reverse=True)
            for run in runs:
                b = self._briefing(run)
                if b is None:
                    continue  # failed trigger, or a session with no valid briefing: skip it
                rec = b["out"]["recommendation"]
                text = "\n".join([
                    f"Summary (agent's words): {b['out'].get('summary', '')}",
                    f"Recommendation, {str(rec.get('kind', '')).replace('_', ' ')} (agent's words): {rec.get('text', '')}",
                    f"Why (agent's words): {rec.get('why', '')}",
                    "Rules cited: " + (", ".join(b["out"].get("rules_applied") or []) or "none"),
                ])
                return {"status": "ok", "run_id": run["id"], "agent": scope["agent"], "brand": scope["brand"],
                        "finished_at": b["finished_at"], "session_id": b["session_id"], "briefing": text}
        return {"status": "empty", "message": "No briefing matches."}
