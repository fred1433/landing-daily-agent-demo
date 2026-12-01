"""Rulebook connector: the bridge between Claude chat and the daily agent.

Four tools: get_latest_briefing, show_rules, remember_feedback, remove_rule.

    # stdio (Claude Code, local)
    python -m connector.server --state recordings/state

    # HTTP with a fixed bearer key (what a Claude chat custom connector would call,
    # once deployed behind HTTPS; see README "Install in Claude chat")
    RULEBOOK_CONNECTOR_KEY=... python -m connector.server --state recordings/state --http --port 8791

    # Production: the two memory stores and the deployment's briefings over the
    # Managed Agents API (ANTHROPIC_API_KEY, RULEBOOK_STORE_ID, INBOX_STORE_ID in the environment)
    python -m connector.server --managed --deployment depl_...:morning-briefing:ostra-linen --http

With a shared key the server cannot know WHO is typing: each rule records the
author the person declared, plus "identified_by: shared key". Never a verified identity.
"""
from __future__ import annotations

import argparse
import hmac
import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from rulebook.rules import Rulebook, ScopeError

INSTRUCTIONS = (
    "Rulebook for the agency's daily agents. When someone corrects a briefing: call get_latest_briefing, "
    "then remember_feedback with that run_id, the output it concerns (recommendation, summary or flags), "
    "the person's name as author, their exact words as original_note, and the preference rewritten as one "
    "short English sentence without the brand name (the scope already carries it). If remember_feedback answers 'pending', ask the person the question it returns; "
    "do not guess the scope."
)


def build_server(state: str | Path | None, auth_mode: str, book: Rulebook | None = None) -> MCPServer:
    book = book or Rulebook(state, auth_mode=auth_mode)
    mcp = MCPServer("rulebook", instructions=INSTRUCTIONS)

    def safe(fn, *a, **kw):
        try:
            return fn(*a, **kw)
        except ScopeError as e:
            return {"status": "error", "message": str(e)}

    @mcp.tool()
    def get_latest_briefing(agent: str | None = None, brand: str | None = None) -> dict:
        """Return the latest successful briefing with its run_id, agent and brand."""
        return safe(book.latest_briefing, agent, brand)

    @mcp.tool()
    def show_rules(brand: str | None = None, include_pending: bool = True) -> dict:
        """List active rules (given to the agent) and pending notes (not given until their scope is confirmed)."""
        return safe(book.show_rules, brand, include_pending)

    @mcp.tool()
    def remember_feedback(rule: str, author: str, run_id: str | None = None, brand: str | None = None,
                          agent: str | None = None, output: str | None = None,
                          original_note: str | None = None, pending_rule_id: str | None = None) -> dict:
        """Save a team preference for later runs.

        Scope is required: pass run_id (brand and agent are taken from that run) or brand and agent,
        plus output (recommendation, summary or flags). With an incomplete scope the note is stored as
        pending, is NOT given to the agent, and a question comes back. To confirm a pending note,
        call again with pending_rule_id and the missing fields.
        """
        return safe(book.remember_feedback, rule, author, run_id=run_id, brand=brand, agent=agent,
                    output=output, original_note=original_note, pending_rule_id=pending_rule_id)

    @mcp.tool()
    def remove_rule(rule_id: str, author: str, reason: str = "") -> dict:
        """Remove an active rule or discard a pending note. Later runs are not given it."""
        return safe(book.remove_rule, rule_id, author, reason)

    return mcp


class BearerKey:
    """ASGI wrapper: every request must carry `Authorization: Bearer <key>`."""

    def __init__(self, app, key: str):
        self.app, self.key = app, key.encode()

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            got = dict(scope.get("headers") or []).get(b"authorization", b"")
            if not hmac.compare_digest(got, b"Bearer " + self.key):
                await send({"type": "http.response.start", "status": 401,
                            "headers": [(b"content-type", b"text/plain")]})
                await send({"type": "http.response.body", "body": b"missing or wrong bearer key"})
                return
        await self.app(scope, receive, send)


def managed_book(deployments: list[str], auth_mode: str) -> Rulebook:
    from connector.managed_backend import ManagedMemoryStore, ManagedRuns
    missing = [k for k in ("ANTHROPIC_API_KEY", "RULEBOOK_STORE_ID", "INBOX_STORE_ID") if not os.environ.get(k)]
    if missing:
        raise SystemExit("--managed needs " + ", ".join(missing) + " in the environment")
    scopes = {}
    for d in deployments:
        parts = d.split(":")
        if len(parts) != 3 or not parts[0].startswith("depl_"):
            raise SystemExit(f"--deployment must look like depl_...:agent:brand, got {d!r}")
        scopes[parts[0]] = {"agent": parts[1], "brand": parts[2]}
    if not scopes:
        raise SystemExit("--managed needs at least one --deployment depl_...:agent:brand")
    return Rulebook(None, auth_mode=auth_mode,
                    active=ManagedMemoryStore(os.environ["RULEBOOK_STORE_ID"]),
                    inbox=ManagedMemoryStore(os.environ["INBOX_STORE_ID"]),
                    runs=ManagedRuns(scopes))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Rulebook connector (MCP server)")
    ap.add_argument("--state", help="local state folder (stores/ and runs/); not used with --managed")
    ap.add_argument("--managed", action="store_true", help="use the Managed Agents memory stores and deployment runs")
    ap.add_argument("--deployment", action="append", default=[], metavar="DEPL:AGENT:BRAND")
    ap.add_argument("--http", action="store_true", help="serve streamable HTTP instead of stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8791)
    a = ap.parse_args(argv)
    if not a.managed and not a.state:
        ap.error("--state is required (or --managed)")
    auth_mode = "shared key" if a.http else "local stdio"
    book = managed_book(a.deployment, auth_mode) if a.managed else None
    if not a.http:
        build_server(a.state, auth_mode=auth_mode, book=book).run()
        return
    key = os.environ.get("RULEBOOK_CONNECTOR_KEY", "")
    if len(key) < 24:
        raise SystemExit("set RULEBOOK_CONNECTOR_KEY (24+ characters) before serving over HTTP")
    import uvicorn
    server = build_server(a.state, auth_mode=auth_mode, book=book)
    app = BearerKey(server.streamable_http_app(host=a.host), key)
    uvicorn.run(app, host=a.host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
