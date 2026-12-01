"""The daily agent, as recorded for this demo.

    python -m agent.briefing --state recordings/state --data data/ostra-linen-week49.json

Each call is a NEW session: `claude -p` with no built-in tools, no MCP servers,
no session persistence and no --resume/--continue. The only memory it gets is the
active rulebook, read through a read_only handle and pasted into the prompt.
(On Managed Agents the same rulebook is a memory store mounted read_only at
/mnt/memory/rulebook/; see managed-agents/.)

Engine for the recordings: Claude Code `claude -p` signed in with a Claude
subscription. The script removes ANTHROPIC_API_KEY from the child environment and
refuses to run unless `claude auth status` reports authMethod "claude.ai".
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from rulebook.rules import AGENTS, load_brands, rules_for_run
from rulebook.store import now_iso
from agent.validator import extract_json, validate

ROOT = Path(__file__).resolve().parent.parent
AGENT = "morning-briefing"
BRUSSELS = ZoneInfo("Europe/Brussels")
FORBIDDEN_RESUME_FLAGS = {"--resume", "-r", "--continue", "-c", "--fork-session"}


def fmt(v, unit):
    if unit == "EUR":
        return f"EUR {v:g}"
    if unit == "%":
        return f"{v:g}%"
    if unit == "x":
        return f"{v:g}x"
    return f"{v:g}"


def build_prompt(data: dict, brand: dict, rules: list[dict]) -> str:
    lines = [f"Brand: {brand['name']} ({brand['about']})", f"Period: {data['period']}", "", "Context:"]
    lines += [f"- {c}" for c in data["context"]]
    lines += ["", "Metrics (id | label | this week | previous week | target):"]
    for m in data["metrics"]:
        tgt = fmt(m["target"], m["unit"]) if "target" in m else "-"
        lines.append(f"- {m['id']} | {m['label']} | {fmt(m['value'], m['unit'])} | {fmt(m['previous'], m['unit'])} | {tgt}")
    lines += ["", "Rulebook for this brand and this briefing (read-only):"]
    if rules:
        for r in rules:
            lines.append(f"- {r['id']} [applies to: {r['output']}] {r['rule']}")
    else:
        lines.append("- (no rules yet)")
    lines += ["", "Write today's briefing as the JSON object described in your instructions."]
    return "\n".join(lines)


def build_command(model: str) -> list[str]:
    cmd = [
        "claude", "-p",
        "--model", model,
        "--tools", "",
        "--strict-mcp-config",
        "--setting-sources", "",
        "--no-session-persistence",
        "--output-format", "json",
        "--system-prompt-file", str(ROOT / "agent" / "system_prompt.md"),
    ]
    assert not FORBIDDEN_RESUME_FLAGS & set(cmd)
    return cmd


def child_env() -> dict:
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    env.pop("ANTHROPIC_AUTH_TOKEN", None)
    return env


def auth_check(env: dict) -> dict:
    out = subprocess.run(["claude", "auth", "status", "--json"], capture_output=True, text=True, env=env, timeout=60)
    st = json.loads(out.stdout)
    info = {"authMethod": st.get("authMethod"), "apiProvider": st.get("apiProvider"), "loggedIn": st.get("loggedIn")}
    if info["authMethod"] != "claude.ai" or not info["loggedIn"]:
        raise SystemExit(f"refusing to run: Claude Code is not signed in with a Claude subscription ({info})")
    return info


def render_markdown(run_id: str, data: dict, brand: dict, out: dict, rules: list[dict], finished_local: str) -> str:
    by_id = {m["id"]: m for m in data["metrics"]}
    rule_by_id = {r["id"]: r for r in rules}
    L = [f"{brand['name']} (fictional brand), {AGENTS[AGENT]['label']}, {run_id}, {finished_local} Europe/Brussels", "",
         "Numbers (printed from the data file):"]
    for m in data["metrics"]:
        flag = "  <- flagged" if m["id"] in out["flags"] else ""
        tgt = f", target {fmt(m['target'], m['unit'])}" if "target" in m else ""
        L.append(f"- {m['label']}: {fmt(m['value'], m['unit'])} (previous {fmt(m['previous'], m['unit'])}{tgt}){flag}")
    rec = out["recommendation"]
    L += ["", f"Summary (agent's words): {out['summary']}", "",
          f"Recommendation, {rec['kind'].replace('_', ' ')} (agent's words): {rec['text']}",
          f"Why (agent's words): {rec['why']}", ""]
    if rules:
        L.append("Rules given to this run:")
        for r in rules:
            mark = "applied" if r["id"] in out["rules_applied"] else "not cited"
            L.append(f"- {r['id']} ({mark}): {r['rule']} [saved {r['created_at'][:10]} by {r['author_declared']}]")
    else:
        L.append("Rules given to this run: none")
    _ = by_id
    return "\n".join(L) + "\n"


def next_run_id(runs_dir: Path) -> str:
    n = len([d for d in runs_dir.glob("run-*") if d.is_dir()]) + 1 if runs_dir.is_dir() else 1
    return f"run-{n:03d}"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run the morning briefing once (one new Claude Code session).")
    ap.add_argument("--state", required=True, help="state folder holding stores/ and runs/")
    ap.add_argument("--data", required=True, help="fictional data file, e.g. data/ostra-linen-week49.json")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--dry-run", action="store_true", help="print the prompt and command, call nothing")
    a = ap.parse_args(argv)

    state = Path(a.state)
    data_path = Path(a.data)
    if not data_path.is_file():
        ap.error(f"data file not found: {data_path}")
    data = json.loads(data_path.read_text(encoding="utf-8"))
    brands = load_brands()
    if data["brand"] not in brands:
        ap.error(f"unknown brand in data file: {data['brand']}")
    brand = brands[data["brand"]]
    rules = rules_for_run(state, AGENT, data["brand"])
    prompt = build_prompt(data, brand, rules)
    cmd = build_command(a.model)
    if a.dry_run:
        print(" ".join(repr(c) if c == "" else c for c in cmd))
        print(prompt)
        return 0
    if not shutil.which("claude"):
        raise SystemExit("claude (Claude Code) is not on PATH")

    env = child_env()
    auth = auth_check(env)
    runs_dir = state / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    run_id = next_run_id(runs_dir)
    rd = runs_dir / run_id
    rd.mkdir()
    started = now_iso()
    (rd / "prompt.txt").write_text(prompt, encoding="utf-8")
    (rd / "rules_given.json").write_text(json.dumps(rules, indent=2, ensure_ascii=False), encoding="utf-8")
    proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, env=env, timeout=600, cwd=rd)
    finished = now_iso()
    try:
        res = json.loads(proc.stdout)
    except json.JSONDecodeError:
        res = {"is_error": True, "result": proc.stdout[-2000:], "stderr": proc.stderr[-2000:]}
    kept = {k: res.get(k) for k in ("type", "subtype", "is_error", "result", "duration_ms", "num_turns", "modelUsage")}
    (rd / "claude_result.json").write_text(json.dumps(kept, indent=2, ensure_ascii=False), encoding="utf-8")

    meta = {
        "run_id": run_id, "agent": AGENT, "brand": data["brand"], "dataset": data["dataset"],
        "started_at": started, "finished_at": finished,
        "engine": "Claude Code `claude -p`, signed in with a Claude subscription (not Managed Agents)",
        "auth": auth, "anthropic_api_key_in_child_env": "ANTHROPIC_API_KEY" in env,
        "models": sorted((res.get("modelUsage") or {}).keys()),
        "command": [c.replace(str(ROOT) + "/", "") for c in cmd], "rules_given": [r["id"] for r in rules],
    }
    errors: list[str] = []
    out = None
    if res.get("is_error") or proc.returncode != 0:
        errors.append(f"claude exited {proc.returncode}: {str(res.get('result'))[:300]}")
    else:
        try:
            out = extract_json(res["result"])
        except Exception as e:  # noqa: BLE001
            errors.append(f"reply is not JSON: {e}")
    if out is not None:
        names = {brand["name"]} | {r.get("author_declared", "").split(" ")[0] for r in rules}
        errors += validate(out, {m["id"] for m in data["metrics"]}, {r["id"] for r in rules}, names)
    meta["status"] = "ok" if not errors else "invalid"
    meta["validation_errors"] = errors
    if out is not None:
        (rd / "briefing.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    if not errors:
        local = datetime.fromisoformat(finished.replace("Z", "+00:00")).astimezone(BRUSSELS).strftime("%Y-%m-%d %H:%M")
        (rd / "briefing.md").write_text(render_markdown(run_id, data, brand, out, rules, local), encoding="utf-8")
    (rd / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"run_id": run_id, "status": meta["status"], "errors": errors}, ensure_ascii=False))
    return 0 if not errors else 2


if __name__ == "__main__":
    sys.exit(main())
