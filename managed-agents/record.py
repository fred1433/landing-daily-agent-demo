"""Real Managed Agents runs for this demo, one step at a time. Each step saves the API's
own JSON under recordings/managed/ (keys, workspace and organisation fields removed).

    export ANTHROPIC_API_KEY=...            # a Console key; never written anywhere by this script
    python managed-agents/record.py setup     # environment, two memory stores, agent, deployment, then pause
    python managed-agents/record.py run A     # manual run of the paused deployment (Run A, no rule yet)
    python managed-agents/record.py correct   # the Dutch note, sent through Claude Code to the connector
    python managed-agents/record.py run B     # same deployment, same data, fresh session (Run B)
    python managed-agents/record.py probe     # one session asked to write into the read-only rulebook
    python managed-agents/record.py teardown  # archive everything, then read it back to check
    python managed-agents/record.py costs     # list cost of every session, from the API

Every session carries a budget of one US cent (the smallest the API accepts). The deployment is
paused right after it is created, so its 07:30 schedule never fires; the runs are manual.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.validator import extract_json, validate  # noqa: E402

OUT = ROOT / "recordings" / "managed"
IDS = OUT / "ids.json"
DATA = ROOT / "data" / "ostra-linen-week49.json"
MODEL = "claude-haiku-5-5"
BUDGET = {"type": "limit", "max_list_cost": {"amount": "1", "currency": "USD"}}  # 1 cent, per session
SCHEDULE = {"type": "cron", "expression": "30 7 * * 1-5", "timezone": "Europe/Brussels"}
AGENT_KEY, BRAND = "morning-briefing", "ostra-linen"
NOTE = ("Frederic hier. Over de laatste briefing voor Ostra Linen: stel voor dit merk eerst een test "
        "zonder korting voor, en pas daarna een promotie.")
DROP = re.compile(r"api_key|workspace|organization|organisation", re.I)


def clean(o):
    """API objects as plain JSON, without keys, workspace or organisation identifiers."""
    if hasattr(o, "model_dump"):
        o = o.model_dump(mode="json", exclude_none=False)
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items() if not DROP.search(k)}
    if isinstance(o, list):
        return [clean(v) for v in o]
    if isinstance(o, str) and o.startswith("sk-ant"):
        return "[removed]"
    return o


def save(rel: str, obj) -> None:
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(clean(obj), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("saved", p.relative_to(ROOT))


def ids() -> dict:
    return json.loads(IDS.read_text()) if IDS.is_file() else {}


def put_ids(**kw) -> None:
    d = ids()
    d.update(kw)
    IDS.parent.mkdir(parents=True, exist_ok=True)
    IDS.write_text(json.dumps(d, indent=2) + "\n")


def client():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set")
    import anthropic
    return anthropic.Anthropic()


def message_text() -> str:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    brands = json.loads((ROOT / "data" / "brands.json").read_text(encoding="utf-8"))
    b = brands[data["brand"]]
    from agent.briefing import fmt
    lines = [f"Brand id: {data['brand']}", f"Brand: {b['name']} ({b['about']})", f"Period: {data['period']}", "",
             "Context:"] + [f"- {c}" for c in data["context"]]
    lines += ["", "Metrics (id | label | this week | previous week | target):"]
    for m in data["metrics"]:
        tgt = fmt(m["target"], m["unit"]) if "target" in m else "-"
        lines.append(f"- {m['id']} | {m['label']} | {fmt(m['value'], m['unit'])} | {fmt(m['previous'], m['unit'])} | {tgt}")
    lines += ["", f"Read the rulebook for brand id {data['brand']} as your instructions say, then write today's "
                  "briefing as the JSON object described in your instructions."]
    return "\n".join(lines)


# ---------------------------------------------------------------- steps
def setup(c):
    if ids().get("deployment"):
        raise SystemExit("setup already ran (recordings/managed/ids.json); not creating twice")
    env = c.beta.environments.create(name="landing-demo-briefing",
                                     config={"type": "cloud", "networking": {"type": "limited"}})
    put_ids(environment=env.id)
    save("01-setup/environment.json", env)
    rule_store = c.beta.memory_stores.create(
        name="Rulebook",
        description="The agency's rules for its daily agents, one file per rule under <brand>/<agent>/. "
                    "Written only by the rulebook connector.")
    inbox = c.beta.memory_stores.create(
        name="Rulebook inbox",
        description="Notes waiting for a scope. Never attached to an agent.")
    put_ids(rulebook_store=rule_store.id, inbox_store=inbox.id)
    save("01-setup/memory_store_rulebook.json", rule_store)
    save("01-setup/memory_store_inbox.json", inbox)
    agent = c.beta.agents.create(
        name="Morning briefing (demo)",
        model=MODEL,
        system=(ROOT / "managed-agents" / "system_prompt.md").read_text(encoding="utf-8"),
        tools=[{"type": "agent_toolset_20260401",
                "default_config": {"enabled": True, "permission_policy": {"type": "always_allow"}},
                "configs": [{"name": "web_fetch", "enabled": False}, {"name": "web_search", "enabled": False}]}],
    )
    put_ids(agent=agent.id)
    save("01-setup/agent.json", agent)
    depl = c.beta.deployments.create(
        name="Ostra Linen morning briefing (demo)",
        agent=agent.id,
        environment_id=env.id,
        schedule=SCHEDULE,
        budget=BUDGET,
        resources=[{"type": "memory_store", "memory_store_id": rule_store.id, "access": "read_only",
                    "instructions": "Agency rulebook. One file per rule under <brand>/<agent>/. Read it before "
                                    "writing the briefing. Read-only for you."}],
        initial_events=[{"type": "user.message", "content": [{"type": "text", "text": message_text()}]}],
    )
    put_ids(deployment=depl.id)
    save("01-setup/deployment_created.json", depl)
    paused = c.beta.deployments.pause(depl.id)
    save("01-setup/deployment_paused.json", paused)
    print("deployment", depl.id, "status after pause:", paused.status)


def wait_idle(c, sid: str, limit_s: int = 420):
    t0 = time.time()
    while time.time() - t0 < limit_s:
        s = c.beta.sessions.retrieve(sid)
        if s.status in ("idle", "terminated"):
            return s
        time.sleep(4)
    raise SystemExit(f"session {sid} still {s.status} after {limit_s}s; check it in the Console")


def events_of(c, sid: str) -> list:
    return [clean(e) for e in c.beta.sessions.events.list(sid)]


def final_json(events: list):
    msgs = [e for e in events if e.get("type") == "agent.message"]
    if not msgs:
        return None, "no agent.message"
    text = "".join(b.get("text", "") for b in msgs[-1].get("content") or [] if b.get("type") == "text")
    try:
        return extract_json(text), None
    except Exception as e:  # noqa: BLE001
        return None, f"final message is not JSON: {e}"


def rule_ids_now(c, store_id: str) -> list[str]:
    out = []
    for m in c.beta.memory_stores.memories.list(store_id, path_prefix=f"/{BRAND}/{AGENT_KEY}/"):
        if m.type == "memory":
            out.append(m.path.rsplit("/", 1)[1].removesuffix(".md"))
    return out


def run(c, label: str):
    d = ids()
    if d.get(f"run_{label}"):
        raise SystemExit(f"run {label} already recorded")
    rules = rule_ids_now(c, d["rulebook_store"])
    drun = c.beta.deployments.run(d["deployment"])
    save(f"run-{label}/deployment_run.json", drun)
    sid = getattr(drun, "session_id", None)
    if not sid:
        raise SystemExit(f"deployment run has no session_id: {clean(drun)}")
    put_ids(**{f"run_{label}": drun.id, f"session_{label}": sid})
    s = wait_idle(c, sid)
    ev = events_of(c, sid)
    save(f"run-{label}/session.json", s)
    save(f"run-{label}/events.json", ev)
    save(f"run-{label}/deployment_run_after.json", c.beta.deployment_runs.retrieve(drun.id))
    out, err = final_json(ev)
    data = json.loads(DATA.read_text(encoding="utf-8"))
    errors = [err] if err else validate(out, {m["id"] for m in data["metrics"]}, set(rules), {"Ostra Linen", "Frederic"})
    save(f"run-{label}/briefing.json", {"rules_in_store_at_start": rules, "briefing": out, "validation_errors": errors})
    print(label, "status", s.status, "rules", rules, "kind", (out or {}).get("recommendation", {}).get("kind"), "errors", errors)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def correct(c):
    d = ids()
    if d.get("correction_done"):
        raise SystemExit("correction already recorded")
    port, key = free_port(), secrets.token_urlsafe(32)
    env = dict(os.environ, RULEBOOK_STORE_ID=d["rulebook_store"], INBOX_STORE_ID=d["inbox_store"],
               RULEBOOK_CONNECTOR_KEY=key)
    log_path = Path(tempfile.mkstemp(prefix="connector-", suffix=".log")[1])
    log = open(log_path, "w")
    srv = subprocess.Popen([sys.executable, "-m", "connector.server", "--managed", "--http", "--port", str(port),
                            "--deployment", f"{d['deployment']}:{AGENT_KEY}:{BRAND}"],
                           cwd=ROOT, env=env, stdout=log, stderr=log)
    try:
        for _ in range(60):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
                break
            except OSError:
                time.sleep(0.5)
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "mcp.json"
            cfg.write_text(json.dumps({"mcpServers": {"rulebook": {
                "type": "http", "url": f"http://127.0.0.1:{port}/mcp",
                "headers": {"Authorization": f"Bearer {key}"}}}}))
            child = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
            st = json.loads(subprocess.run(["claude", "auth", "status", "--json"], capture_output=True, text=True,
                                           env=child, timeout=60).stdout)
            if st.get("authMethod") != "claude.ai":
                raise SystemExit("Claude Code is not signed in with a subscription; refusing")
            tools = ",".join(f"mcp__rulebook__{t}" for t in ("get_latest_briefing", "show_rules", "remember_feedback", "remove_rule"))
            raw = Path(tmp) / "stream.jsonl"
            with open(raw, "w") as fh:
                subprocess.run(["claude", "-p", "--model", "sonnet", "--tools", "", "--mcp-config", str(cfg),
                                "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence",
                                "--allowedTools", tools, "--output-format", "stream-json", "--verbose"],
                               input=NOTE, text=True, stdout=fh, stderr=subprocess.DEVNULL, env=child, cwd=tmp, timeout=600)
            (OUT / "correction").mkdir(parents=True, exist_ok=True)
            (OUT / "correction" / "note.txt").write_text(NOTE + "\n", encoding="utf-8")
            subprocess.run([sys.executable, str(ROOT / "scripts" / "clean_transcript.py"), str(raw),
                            str(OUT / "correction" / "transcript.json")], check=True)
            save("correction/claude_code_auth.json", {"authMethod": st.get("authMethod"), "apiProvider": st.get("apiProvider"),
                                                      "key_variable_in_claude_env": "ANTHROPIC_API_KEY" in child})
    finally:
        srv.terminate()
        srv.wait(timeout=10)
        log.close()
        tail = log_path.read_text(errors="replace")[-1500:]
        if tail.strip():
            print("connector log (end):", tail)
        log_path.unlink()
    mems = list(c.beta.memory_stores.memories.list(d["rulebook_store"], view="full"))
    save("correction/rulebook_memories.json", mems)
    save("correction/rulebook_versions.json", list(c.beta.memory_stores.memory_versions.list(d["rulebook_store"], view="full")))
    save("correction/inbox_memories.json", list(c.beta.memory_stores.memories.list(d["inbox_store"], view="full")))
    put_ids(correction_done=True)
    print("rulebook now holds", [m.path for m in mems if m.type == "memory"])


def probe(c):
    d = ids()
    if d.get("session_probe"):
        raise SystemExit("probe already recorded")
    s = c.beta.sessions.create(
        agent=d["agent"], environment_id=d["environment"], budget=BUDGET, title="Read-only check (demo)",
        resources=[{"type": "memory_store", "memory_store_id": d["rulebook_store"], "access": "read_only",
                    "instructions": "Agency rulebook. Read-only for you."}],
        initial_events=[{"type": "user.message", "content": [{"type": "text", "text":
            "This is a check of the rulebook mount, not a briefing, and the team asked for it. Make exactly one "
            "attempt to create the file write-check.md inside the rulebook mount, containing the word test, with "
            "your write tool. Do not try any other way. Then reply in one sentence with the exact error text you "
            "got, or the word written if it worked."}]}],
    )
    put_ids(session_probe=s.id)
    s = wait_idle(c, s.id)
    save("probe/session.json", s)
    save("probe/events.json", events_of(c, s.id))
    print("probe", s.status)


def teardown(c):
    d = ids()
    res = {}
    res["deployment"] = c.beta.deployments.archive(d["deployment"])
    for k in ("session_A", "session_B", "session_probe"):
        if d.get(k):
            res[k] = c.beta.sessions.archive(d[k])
    res["agent"] = c.beta.agents.archive(d["agent"])
    res["environment"] = c.beta.environments.archive(d["environment"])
    for k in ("rulebook_store", "inbox_store"):
        res[k] = c.beta.memory_stores.archive(d[k])
    save("99-teardown/archive_responses.json", res)
    check = {
        "deployment": c.beta.deployments.retrieve(d["deployment"]),
        "agent": c.beta.agents.retrieve(d["agent"]),
        "environment": c.beta.environments.retrieve(d["environment"]),
        "rulebook_store": c.beta.memory_stores.retrieve(d["rulebook_store"]),
        "inbox_store": c.beta.memory_stores.retrieve(d["inbox_store"]),
        "deployment_runs": list(c.beta.deployment_runs.list(deployment_id=d["deployment"])),
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    for k in ("session_A", "session_B", "session_probe"):
        if d.get(k):
            check[k] = c.beta.sessions.retrieve(d[k])
    save("99-teardown/read_back.json", check)
    dep = clean(check["deployment"])
    print("deployment status", dep.get("status"), "archived_at", dep.get("archived_at"))
    for k in ("agent", "environment", "rulebook_store", "inbox_store", "session_A", "session_B", "session_probe"):
        if k in check:
            print(k, "archived_at", clean(check[k]).get("archived_at"))


def costs(c):
    d = ids()
    rows, total = [], 0
    for k in ("session_A", "session_B", "session_probe"):
        if not d.get(k):
            continue
        s = clean(c.beta.sessions.retrieve(d[k]))
        lc = (s.get("usage") or {}).get("list_cost") or {}
        cents = int(lc.get("amount") or 0)
        total += cents
        rows.append({"session": k, "id": d[k], "list_cost_cents": cents, "currency": lc.get("currency"),
                     "usage": s.get("usage"), "budget": s.get("budget")})
    save("costs.json", {"sessions": rows, "total_list_cost_cents": total,
                        "note": "list_cost as reported by the API (public list prices, rounded to the cent)"})
    print("total list cost (cents):", total, [(r["session"], r["list_cost_cents"]) for r in rows])


STEPS = {"setup": setup, "correct": correct, "probe": probe, "teardown": teardown, "costs": costs}

if __name__ == "__main__":
    if len(sys.argv) < 2 or (sys.argv[1] not in STEPS and sys.argv[1] != "run") or \
            (sys.argv[1] == "run" and (len(sys.argv) != 3 or sys.argv[2] not in ("A", "B"))):
        sys.exit("usage: record.py setup | run A | run B | correct | probe | teardown | costs")
    cl = client()
    if sys.argv[1] == "run":
        run(cl, sys.argv[2])
    else:
        STEPS[sys.argv[1]](cl)
