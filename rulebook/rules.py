"""Rulebook logic shared by the connector (writes) and the daily agent (reads).

Two stores:
- ``rulebook``        active rules. Mounted read_only for the agent. Path: /<brand>/<agent>/<rule_id>.md
- ``rulebook-inbox``  notes whose scope is incomplete ("pending"). Never given to the agent.

Every rule carries its scope (agent, brand, output), a date, a declared author,
how the author was identified, and a status.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .store import Conflict, MemoryStore, NotFound, now_iso

ROOT = Path(__file__).resolve().parent.parent

AGENTS = {
    "morning-briefing": {
        "label": "07:30 morning briefing",
        "outputs": ["recommendation", "summary", "flags"],
    }
}


def load_brands(data_dir: Path = ROOT / "data") -> dict:
    return json.loads((data_dir / "brands.json").read_text(encoding="utf-8"))


FIELDS = ["rule", "status", "agent", "brand", "output", "created_at", "author_declared",
          "identified_by", "source_run_id", "original_note"]


def render_rule(rule_id: str, d: dict) -> str:
    lines = [f"# {rule_id}"]
    for k in FIELDS:
        v = d.get(k)
        if v not in (None, ""):
            lines.append(f"{k}: {str(v).replace(chr(10), ' ').strip()}")
    return "\n".join(lines) + "\n"


def parse_rule(content: str) -> dict:
    out: dict = {}
    for line in content.splitlines():
        if line.startswith("# "):
            out["id"] = line[2:].strip()
        elif ": " in line:
            k, v = line.split(": ", 1)
            out[k.strip()] = v.strip()
    return out


def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def rule_id_for(agent: str, brand: str, output: str, rule: str) -> str:
    h = hashlib.sha256(f"{agent}|{brand}|{output}|{normalize(rule)}".encode()).hexdigest()[:6]
    return f"rule-{h}"


def note_id_for(rule: str) -> str:
    return "note-" + hashlib.sha256(normalize(rule).encode()).hexdigest()[:6]


class ScopeError(ValueError):
    pass


class Rulebook:
    """Write side. Only the connector holds one of these."""

    def __init__(self, state_dir: str | Path, auth_mode: str = "local stdio"):
        self.state_dir = Path(state_dir)
        self.active = MemoryStore(self.state_dir / "stores", "rulebook")
        self.inbox = MemoryStore(self.state_dir / "stores", "rulebook-inbox")
        self.runs_dir = self.state_dir / "runs"
        self.auth_mode = auth_mode
        self.brands = load_brands()

    def brand_id(self, brand: str | None) -> str | None:
        """Accept the id ("ostra-linen") or the display name ("Ostra Linen")."""
        if not brand:
            return brand
        for bid, b in self.brands.items():
            if brand.strip().lower() in (bid, b["name"].lower()):
                return bid
        return brand.strip()

    # ---------- runs ----------
    def run_meta(self, run_id: str) -> dict:
        f = self.runs_dir / run_id / "meta.json"
        if not f.is_file():
            raise ScopeError(f"unknown run_id {run_id!r}")
        return json.loads(f.read_text(encoding="utf-8"))

    def latest_briefing(self, agent: str | None = None, brand: str | None = None) -> dict:
        brand = self.brand_id(brand)
        if not self.runs_dir.is_dir():
            return {"status": "empty", "message": "No briefing has run yet."}
        metas = []
        for d in self.runs_dir.iterdir():
            m = d / "meta.json"
            if m.is_file():
                meta = json.loads(m.read_text(encoding="utf-8"))
                if meta.get("status") != "ok":
                    continue
                if agent and meta["agent"] != agent:
                    continue
                if brand and meta["brand"] != brand:
                    continue
                metas.append(meta)
        if not metas:
            return {"status": "empty", "message": "No briefing matches."}
        meta = max(metas, key=lambda m: m["finished_at"])
        text = (self.runs_dir / meta["run_id"] / "briefing.md").read_text(encoding="utf-8")
        return {"status": "ok", "run_id": meta["run_id"], "agent": meta["agent"], "brand": meta["brand"],
                "finished_at": meta["finished_at"], "briefing": text}

    # ---------- rules ----------
    def show_rules(self, brand: str | None = None, include_pending: bool = True) -> dict:
        brand = self.brand_id(brand)
        prefix = f"/{brand}/" if brand else "/"
        active = [parse_rule(m["content"]) for m in self.active.list(prefix)]
        pending = [parse_rule(m["content"]) for m in self.inbox.list("/")] if include_pending else []
        if brand:
            pending = [p for p in pending if p.get("brand") in (None, brand)]
        return {"active": active, "pending": pending}

    def remember_feedback(self, rule: str, author: str, run_id: str | None = None,
                          brand: str | None = None, agent: str | None = None, output: str | None = None,
                          original_note: str | None = None, pending_rule_id: str | None = None) -> dict:
        rule = (rule or "").strip()
        brand = self.brand_id(brand)
        author = (author or "").strip()
        if not rule:
            raise ScopeError("rule is empty: write the preference as one sentence")
        if not author:
            raise ScopeError("author is required (the name of the person giving the feedback)")
        if run_id:
            meta = self.run_meta(run_id)
            agent = agent or meta["agent"]
            brand = brand or meta["brand"]
            if meta["agent"] != agent or meta["brand"] != brand:
                raise ScopeError(f"run {run_id} is {meta['agent']} for {meta['brand']}, not {agent} for {brand}")
        if brand and brand not in self.brands:
            raise ScopeError(f"unknown brand {brand!r}; known: {', '.join(self.brands)}")
        if agent and agent not in AGENTS:
            raise ScopeError(f"unknown agent {agent!r}; known: {', '.join(AGENTS)}")
        if output and agent and output not in AGENTS[agent]["outputs"]:
            raise ScopeError(f"unknown output {output!r} for {agent}; known: {', '.join(AGENTS[agent]['outputs'])}")

        record = {
            "rule": rule,
            "agent": agent,
            "brand": brand,
            "output": output,
            "created_at": now_iso(),
            "author_declared": author,
            "identified_by": self.auth_mode,
            "source_run_id": run_id,
            "original_note": original_note,
        }
        missing = [k for k in ("brand", "agent", "output") if not record[k]]
        actor = f"{author} (declared, {self.auth_mode})"

        if missing:
            nid = note_id_for(rule)
            record["status"] = "pending"
            try:
                self.inbox.create(f"/{nid}.md", render_rule(nid, record), actor)
            except Conflict:
                pass
            question = "Which " + " and ".join(missing) + " should this apply to?"
            choices = {"brand": list(self.brands), "agent": list(AGENTS),
                       "output": sorted({o for a in AGENTS.values() for o in a["outputs"]})}
            return {"status": "pending", "rule_id": nid, "missing": missing, "question": question,
                    "choices": {k: choices[k] for k in missing},
                    "message": "Saved as pending. It is NOT given to the agent until the scope is confirmed "
                               "(call remember_feedback again with pending_rule_id and the missing fields)."}

        rid = rule_id_for(agent, brand, output, rule)
        record["status"] = "active"
        path = f"/{brand}/{agent}/{rid}.md"
        try:
            self.active.create(path, render_rule(rid, record), actor)
        except Conflict:
            return {"status": "duplicate", "rule_id": rid, "message": "This rule is already active; nothing changed."}
        if pending_rule_id:
            try:
                self.inbox.delete(f"/{pending_rule_id}.md", actor, note=f"confirmed as {rid}")
            except NotFound:
                pass
        return {"status": "active", "rule_id": rid, "path": path, "scope": {"agent": agent, "brand": brand, "output": output},
                "message": f"Saved. The next {agent} run for {self.brands[brand]['name']} will be given this rule."}

    def remove_rule(self, rule_id: str, author: str, reason: str = "") -> dict:
        actor = f"{(author or 'unknown').strip()} (declared, {self.auth_mode})"
        for m in self.active.list("/"):
            if m["path"].endswith(f"/{rule_id}.md"):
                self.active.delete(m["path"], actor, note=reason)
                return {"status": "removed", "rule_id": rule_id, "message": "Removed. Later runs will not be given it."}
        try:
            self.inbox.delete(f"/{rule_id}.md", actor, note=reason)
            return {"status": "removed", "rule_id": rule_id, "message": "Pending note discarded."}
        except NotFound:
            return {"status": "not_found", "rule_id": rule_id, "message": "No active rule or pending note has this id."}


def rules_for_run(state_dir: str | Path, agent: str, brand: str) -> list[dict]:
    """Read side, used by the daily agent: a read_only handle on the active store only."""
    store = MemoryStore(Path(state_dir) / "stores", "rulebook", read_only=True)
    rules = [parse_rule(m["content"]) for m in store.list(f"/{brand}/{agent}/")] if store.mem_dir.is_dir() else []
    return [r for r in rules if r.get("status") == "active"]
