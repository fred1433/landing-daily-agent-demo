"""Builds site/demo-data.js from the recordings, so the page shows the recorded text exactly."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
S = ROOT / "recordings" / "state"


def run(rid):
    d = S / "runs" / rid
    meta = json.loads((d / "meta.json").read_text())
    out = json.loads((d / "briefing.json").read_text())
    data = json.loads((ROOT / "data" / f"{meta['dataset']}.json").read_text())
    rules = json.loads((d / "rules_given.json").read_text())
    return {"run_id": rid, "finished_at": meta["finished_at"], "models": meta["models"], "auth": meta["auth"]["authMethod"],
            "dataset": meta["dataset"], "context": data["context"], "metrics": data["metrics"], "out": out,
            "rules_given": [{"id": r["id"], "rule": r["rule"], "author": r["author_declared"], "created_at": r["created_at"]} for r in rules]}


def transcript(name):
    d = ROOT / "recordings" / name
    return {"note": (d / "note.txt").read_text().strip(), "events": json.loads((d / "transcript.json").read_text())}


rule_files = sorted((S / "stores" / "rulebook" / "memories").rglob("*.md"))
versions = [json.loads(l) for l in (S / "stores" / "rulebook" / "versions.jsonl").read_text().splitlines() if l.strip()]
inbox = S / "stores" / "rulebook-inbox" / "memories"
demo = {
    "brand": json.loads((ROOT / "data" / "brands.json").read_text())["ostra-linen"],
    "runs": [run(r) for r in ("run-001", "run-002", "run-003")],
    "feedback": [transcript("feedback-1"), transcript("feedback-2")],
    "rule_file": {"path": "/" + rule_files[0].relative_to(S / "stores" / "rulebook" / "memories").as_posix(),
                  "content": rule_files[0].read_text()},
    "versions": [{k: v for k, v in e.items() if k != "content"} for e in versions],
    "inbox_count": len(list(inbox.rglob("*.md"))) if inbox.is_dir() else 0,
}
(ROOT / "site" / "demo-data.js").write_text("window.DEMO = " + json.dumps(demo, indent=1, ensure_ascii=False) + ";\n")
print("ok", len(demo["runs"]), "runs,", len(demo["versions"]), "versions, inbox", demo["inbox_count"])
