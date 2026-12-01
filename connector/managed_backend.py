"""Production backend: the same store interface, over the Managed Agents memory store API.

NOT executed in this demo (it needs an API key and would cost money). Endpoints and
headers follow https://platform.claude.com/docs/en/managed-agents/memory, read 2026-12-01:

- POST   /v1/memory_stores/{store}/memories              {"path", "content"}   create (does not overwrite)
- GET    /v1/memory_stores/{store}/memories?path_prefix=  list
- GET    /v1/memory_stores/{store}/memories/{memory_id}    read (returns content and content_sha256)
- POST   /v1/memory_stores/{store}/memories/{memory_id}    update, optional {"precondition": {"type": "content_sha256", ...}}
- DELETE /v1/memory_stores/{store}/memories/{memory_id}
- header anthropic-beta: agent-memory-2026-07-22 ONLY (sending managed-agents-2026-04-01 too returns 400)

Swap it in with: Rulebook.active = ManagedMemoryStore(os.environ["RULEBOOK_STORE_ID"]), same for inbox.
The unit test tests/test_managed_backend.py checks the requests it would send, with no network.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

from rulebook.store import Conflict, NotFound

API = "https://api.anthropic.com"
HEADERS = {
    "anthropic-version": "2026-10-21",
    "anthropic-beta": "agent-memory-2026-07-22",
    "content-type": "application/json",
}


class ManagedMemoryStore:
    read_only = False

    def __init__(self, store_id: str, api_key: str | None = None, opener=None):
        self.store_id = store_id
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self.opener = opener or urllib.request.urlopen

    def _req(self, method: str, path: str, body: dict | None = None, query: dict | None = None):
        url = f"{API}/v1/memory_stores/{self.store_id}/memories{path}"
        if query:
            url += "?" + urllib.parse.urlencode(query)
        req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None)
        for k, v in HEADERS.items():
            req.add_header(k, v)
        req.add_header("x-api-key", self.api_key)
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

    def _id_for(self, path: str) -> str:
        folder = path.rsplit("/", 1)[0] + "/"
        for item in self._req("GET", "", query={"path_prefix": folder, "depth": 1}).get("data", []):
            if item.get("type") == "memory" and item.get("path") == path:
                return item["id"]
        raise NotFound(path)

    def get(self, path: str) -> dict:
        m = self._req("GET", f"/{self._id_for(path)}")
        return {"path": m["path"], "content": m["content"], "content_sha256": m["content_sha256"]}

    def list(self, path_prefix: str = "/") -> list[dict]:
        items = self._req("GET", "", query={"path_prefix": path_prefix}).get("data", [])
        return [self.get(i["path"]) for i in items if i.get("type") == "memory"]

    def create(self, path: str, content: str, actor: str) -> dict:
        # actor is kept inside the rule text (author_declared, identified_by); the API
        # attributes the version to the API key that made the call.
        try:
            self._id_for(path)
            raise Conflict(f"{path} already exists")
        except NotFound:
            pass
        return self._req("POST", "", {"path": path, "content": content})

    def update(self, path: str, content: str, actor: str, precondition_sha256: str | None = None) -> dict:
        body = {"content": content}
        if precondition_sha256:
            body["precondition"] = {"type": "content_sha256", "content_sha256": precondition_sha256}
        return self._req("POST", f"/{self._id_for(path)}", body)

    def delete(self, path: str, actor: str, note: str = "") -> None:
        self._req("DELETE", f"/{self._id_for(path)}")
