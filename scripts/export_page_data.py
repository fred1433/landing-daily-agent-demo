"""Builds site/demo-data.js from the recordings, so the page shows recorded text and API values exactly.

Main scene: the real Managed Agents runs (recordings/managed/). The earlier Claude Code
recordings (recordings/state/, recordings/feedback-2/) feed only the details panel.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
M = ROOT / "recordings" / "managed"


def j(rel):
    return json.loads((M / rel).read_text(encoding="utf-8"))


def tool_steps(events):
    """Each built-in tool call with its input and result text, in order."""
    out, pending = [], {}
    for e in events:
        if e["type"] == "agent.tool_use":
            pending[e["id"]] = {"tool": e["name"], "input": e.get("input"), "at": e.get("processed_at")}
        elif e["type"] == "agent.tool_result":
            step = pending.pop(e.get("tool_use_id"), None) or {"tool": "?", "input": None}
            step["result"] = "".join(b.get("text", "") for b in e.get("content") or [] if b.get("type") == "text")
            step["is_error"] = e.get("is_error")
            out.append(step)
    return out


def run(label):
    r = j(f"run-{label}/deployment_run_after.json")
    s = j(f"run-{label}/session.json")
    ev = j(f"run-{label}/events.json")
    b = j(f"run-{label}/briefing.json")
    last = [e for e in ev if e["type"] == "agent.message"][-1]
    idle = [e for e in ev if e["type"] == "session.status_idle"][-1]
    return {"label": label, "deployment_run_id": r["id"], "trigger": r["trigger_context"]["type"],
            "session_id": s["id"], "created_at": s["created_at"], "finished_at": last["processed_at"],
            "stop_reason": idle["stop_reason"]["type"], "agent_version": r["agent"]["version"],
            "rules_in_store": b["rules_in_store_at_start"], "out": b["briefing"],
            "validation_errors": b["validation_errors"], "steps": tool_steps(ev),
            "usage": s["usage"], "budget": s["budget"]}


costs = j("costs.json")
cost_by = {r["session"]: r for r in costs["sessions"]}
setup_dep = j("01-setup/deployment_created.json")
paused = j("01-setup/deployment_paused.json")
agent = j("01-setup/agent.json")
mems = [m for m in j("correction/rulebook_memories.json") if m["type"] == "memory"]
versions = j("correction/rulebook_versions.json")
probe_ev = j("probe/events.json")
probe_s = j("probe/session.json")
back = j("99-teardown/read_back.json")
listing = j("99-teardown/deployments_list.json")
data = json.loads((ROOT / "data" / "ostra-linen-week49.json").read_text(encoding="utf-8"))
transcript = j("correction/transcript.json")

runs = {k: run(k) for k in ("A", "B")}
runs["A"]["computed_usd"] = cost_by["session_A"]["computed_list_cost_usd"]
runs["B"]["computed_usd"] = cost_by["session_B"]["computed_list_cost_usd"]
for k in ("A", "B"):
    runs[k]["list_cost_cents"] = cost_by[f"session_{k}"]["list_cost_cents"]

demo = {
    "brand": json.loads((ROOT / "data" / "brands.json").read_text())["ostra-linen"],
    "metrics": data["metrics"],
    "agent": {"model": agent["model"]["id"], "version": agent["version"], "created_at": agent["created_at"]},
    "deployment": {"id": setup_dep["id"], "created_at": setup_dep["created_at"], "schedule": setup_dep["schedule"],
                   "budget": setup_dep["budget"], "resources": setup_dep["resources"],
                   "paused_at": paused["updated_at"], "paused_reason": paused["paused_reason"],
                   "archived_at": back["deployment"]["archived_at"],
                   "upcoming_after_archive": back["deployment"]["schedule"]["upcoming_runs_at"],
                   "last_scheduled_run_at": back["deployment"]["schedule"]["last_run_at"],
                   "listed_unarchived": len(listing["GET /v1/deployments (default, archived excluded)"])},
    "runs": runs,
    "correction": {"note": (M / "correction" / "note.txt").read_text(encoding="utf-8").strip(),
                   "events": transcript,
                   "memory": {"path": mems[0]["path"], "content": mems[0]["content"], "id": mems[0]["id"],
                              "created_at": mems[0]["created_at"]},
                   "versions": [{k: v.get(k) for k in ("id", "operation", "created_at", "created_by", "path")} for v in versions],
                   "auth": j("correction/claude_code_auth.json")},
    "probe": {"session_id": probe_s["id"], "created_at": probe_s["created_at"], "steps": tool_steps(probe_ev),
              "computed_usd": cost_by["session_probe"]["computed_list_cost_usd"],
              "list_cost_cents": cost_by["session_probe"]["list_cost_cents"]},
    "archived": {k: back[k]["archived_at"] for k in ("deployment", "agent", "environment", "rulebook_store", "inbox_store",
                                                     "session_A", "session_B", "session_probe")},
    "costs": {"computed_total_usd": costs["computed_total_usd"], "list_cost_total_cents": costs["total_list_cost_cents"]},
    "claude_code_note2": {"note": (ROOT / "recordings" / "feedback-2" / "note.txt").read_text(encoding="utf-8").strip()},
}
(ROOT / "site" / "demo-data.js").write_text("window.DEMO = " + json.dumps(demo, indent=1, ensure_ascii=False) + ";\n")
print("ok: runs", list(runs), "memory", demo["correction"]["memory"]["path"], "total $", demo["costs"]["computed_total_usd"])
