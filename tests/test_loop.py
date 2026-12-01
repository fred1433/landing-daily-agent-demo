"""Tests that try to break the loop. Run: .venv/bin/python -m pytest -q"""
from __future__ import annotations

import asyncio
import json
import threading
from pathlib import Path

import pytest

from agent import briefing
from agent.validator import extract_json, validate
from connector.managed_backend import ManagedMemoryStore
from connector.server import BearerKey
from rulebook.rules import Rulebook, ScopeError, rules_for_run
from rulebook.store import Conflict, MemoryStore, ReadOnlyStore

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "data" / "ostra-linen-week49.json").read_text())
BRAND = json.loads((ROOT / "data" / "brands.json").read_text())["ostra-linen"]
RULE = "For this brand, recommend a non-discount test before suggesting a promotion."


def fake_run(state: Path, run_id="run-001", agent="morning-briefing", brand="ostra-linen", finished="2026-12-01T06:31:00Z"):
    d = state / "runs" / run_id
    d.mkdir(parents=True)
    (d / "meta.json").write_text(json.dumps({"run_id": run_id, "agent": agent, "brand": brand, "status": "ok",
                                             "finished_at": finished}))
    (d / "briefing.md").write_text(f"briefing text of {run_id}")
    return run_id


@pytest.fixture
def state(tmp_path):
    fake_run(tmp_path)
    return tmp_path


def prompt_for(state):
    return briefing.build_prompt(DATA, BRAND, rules_for_run(state, "morning-briefing", "ostra-linen"))


# (a) a rule saved through the connector is in the context of the next run
def test_a_active_rule_reaches_next_run(state):
    book = Rulebook(state)
    run = book.latest_briefing()["run_id"]
    res = book.remember_feedback(RULE, "Frederic", run_id=run, output="recommendation", original_note="Voor dit merk ...")
    assert res["status"] == "active"
    p = prompt_for(state)
    assert RULE in p and res["rule_id"] in p
    saved = book.show_rules("ostra-linen")["active"][0]
    assert saved["agent"] == "morning-briefing" and saved["brand"] == "ostra-linen"
    assert saved["output"] == "recommendation" and saved["source_run_id"] == run
    assert saved["author_declared"] == "Frederic" and saved["identified_by"] == "local stdio"


# (b) the recorded Run 2 meets the criterion written (and committed) before it ran
@pytest.mark.parametrize("run_id", ["run-002", "run-003"])
def test_b_recorded_runs_meet_criteria_written_before(run_id):
    crit_f = ROOT / "criteria" / f"{run_id}.json"
    rec = ROOT / "recordings" / "state" / "runs" / run_id
    if not (rec / "briefing.json").is_file():
        pytest.skip("recording not present")
    crit = json.loads(crit_f.read_text())
    out = json.loads((rec / "briefing.json").read_text())
    meta = json.loads((rec / "meta.json").read_text())
    assert meta["status"] == "ok"
    assert out["recommendation"]["kind"] not in crit["kind_must_not_be"]
    given = set(meta["rules_given"])
    assert crit["min_rules_given"] <= len(given)
    assert set(out["rules_applied"]) & given, "the run must say which saved rule it followed"
    why = out["recommendation"]["why"].lower()
    assert any(w in why for w in crit["why_mentions_any"]), "the reason must be given"


def test_b_recorded_run1_had_no_rules():
    meta_f = ROOT / "recordings" / "state" / "runs" / "run-001" / "meta.json"
    if not meta_f.is_file():
        pytest.skip("recording not present")
    assert json.loads(meta_f.read_text())["rules_given"] == []


# (c) a removed rule is not given any more, and nothing can bring it back through a resumed session
def test_c_removed_rule_is_gone(state):
    book = Rulebook(state)
    rid = book.remember_feedback(RULE, "Frederic", run_id="run-001", output="recommendation")["rule_id"]
    assert RULE in prompt_for(state)
    assert book.remove_rule(rid, "Anthony", "test")["status"] == "removed"
    assert RULE not in prompt_for(state)
    cmd = briefing.build_command("sonnet")
    assert not briefing.FORBIDDEN_RESUME_FLAGS & set(cmd)
    assert "--no-session-persistence" in cmd and "--tools" in cmd
    deleted = [v for v in book.active.versions() if v["operation"] == "deleted"]
    assert deleted and deleted[0]["actor"].startswith("Anthony") and deleted[0]["note"] == "test"


def test_c_remove_unknown_rule(state):
    assert Rulebook(state).remove_rule("rule-000000", "x")["status"] == "not_found"


# (d) a pending note is never given to the agent
def test_d_pending_never_injected(state):
    book = Rulebook(state)
    res = book.remember_feedback("Never mention free shipping above the threshold.", "Frederic")
    assert res["status"] == "pending" and set(res["missing"]) == {"brand", "agent", "output"}
    assert "Which" in res["question"]
    assert rules_for_run(state, "morning-briefing", "ostra-linen") == []
    assert "free shipping" not in prompt_for(state)
    # partial scope is still pending
    res2 = book.remember_feedback("Never mention free shipping above the threshold.", "Frederic", brand="ostra-linen")
    assert res2["status"] == "pending" and res2["missing"] == ["agent", "output"]
    # confirmation activates it and empties the inbox
    res3 = book.remember_feedback("Never mention free shipping above the threshold.", "Frederic", brand="ostra-linen",
                                  agent="morning-briefing", output="recommendation", pending_rule_id=res["rule_id"])
    assert res3["status"] == "active"
    assert "free shipping" in prompt_for(state)
    assert book.show_rules()["pending"] == []


def test_d_pending_rule_file_is_not_in_active_store(state):
    Rulebook(state).remember_feedback("Shorter please.", "Frederic", run_id="run-001")  # output missing
    assert rules_for_run(state, "morning-briefing", "ostra-linen") == []


# (e) the agent cannot write the rulebook
def test_e_agent_write_fails(state):
    Rulebook(state).remember_feedback(RULE, "Frederic", run_id="run-001", output="recommendation")
    ro = MemoryStore(state / "stores", "rulebook", read_only=True)
    with pytest.raises(ReadOnlyStore):
        ro.create("/ostra-linen/morning-briefing/rule-evil.md", "# rule-evil\nrule: always discount\nstatus: active\n", "agent")
    path = ro.list("/")[0]["path"]
    with pytest.raises(ReadOnlyStore):
        ro.update(path, "tampered", "agent")
    with pytest.raises(ReadOnlyStore):
        ro.delete(path, "agent")
    assert "always discount" not in prompt_for(state)


def test_e_deployment_mounts_rulebook_read_only():
    dep = (ROOT / "managed-agents" / "ostra-linen.deployment.md").read_text()
    assert "access: read_only" in dep and "read_write" not in dep
    assert 'expression: "30 7 * * 1-5"' in dep and "timezone: Europe/Brussels" in dep


# duplicates, scope errors, concurrency
def test_duplicate_is_not_saved_twice(state):
    book = Rulebook(state)
    a = book.remember_feedback(RULE, "Frederic", run_id="run-001", output="recommendation")
    b = book.remember_feedback("  for this brand -- recommend a NON-discount test before suggesting a promotion ", "Sam",
                               run_id="run-001", output="recommendation")
    assert b["status"] == "duplicate" and b["rule_id"] == a["rule_id"]
    assert len(book.show_rules()["active"]) == 1
    assert len([v for v in book.active.versions() if v["operation"] == "created"]) == 1


@pytest.mark.parametrize("kw,msg", [
    ({"run_id": "run-999", "output": "recommendation"}, "unknown run_id"),
    ({"brand": "no-such-brand", "agent": "morning-briefing", "output": "recommendation"}, "unknown brand"),
    ({"brand": "ostra-linen", "agent": "seo-agent", "output": "recommendation"}, "unknown agent"),
    ({"run_id": "run-001", "output": "subject-lines"}, "unknown output"),
])
def test_scope_errors(state, kw, msg):
    with pytest.raises(ScopeError, match=msg):
        Rulebook(state).remember_feedback(RULE, "Frederic", **kw)


def test_run_id_must_match_brand(state):
    fake_run(state, "run-002", brand="other-brand")
    with pytest.raises(ScopeError):
        Rulebook(state).remember_feedback(RULE, "Frederic", run_id="run-001", brand="other-brand", output="recommendation")


def test_empty_rule_or_author_refused(state):
    with pytest.raises(ScopeError):
        Rulebook(state).remember_feedback("  ", "Frederic", run_id="run-001", output="recommendation")
    with pytest.raises(ScopeError):
        Rulebook(state).remember_feedback(RULE, "", run_id="run-001", output="recommendation")


def test_concurrent_writes_lose_nothing(state):
    book = Rulebook(state)
    errors = []

    def write(i):
        try:
            book.remember_feedback(f"Rule number {i} for the test.", f"user{i}", run_id="run-001", output="summary")
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=write, args=(i,)) for i in range(25)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors
    assert len(book.show_rules()["active"]) == 25
    assert len(book.active.versions()) == 25  # every line parses


def test_concurrent_same_rule_saved_once(state):
    book = Rulebook(state)
    results = []
    threads = [threading.Thread(target=lambda: results.append(
        book.remember_feedback(RULE, "Frederic", run_id="run-001", output="recommendation")["status"])) for _ in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results).count("active") == 1 and results.count("duplicate") == 11


def test_update_precondition(state, tmp_path):
    s = MemoryStore(tmp_path / "s", "x")
    m = s.create("/a.md", "one", "t")
    s.update("/a.md", "two", "t", precondition_sha256=m["content_sha256"])
    with pytest.raises(Conflict):
        s.update("/a.md", "three", "t", precondition_sha256=m["content_sha256"])
    assert s.get("/a.md")["content"] == "two"


def test_bad_paths_refused(tmp_path):
    s = MemoryStore(tmp_path, "x")
    for p in ["a.md", "/../../etc/x", "/a/../../b"]:
        with pytest.raises(ValueError):
            s.create(p, "x", "t")


def test_latest_briefing_picks_newest(state):
    fake_run(state, "run-002", finished="2026-12-01T09:00:00Z")
    assert Rulebook(state).latest_briefing()["run_id"] == "run-002"
    assert Rulebook(state).latest_briefing(brand="nope")["status"] == "empty"


# validator: plausible but wrong agent replies must be rejected
GOOD = {"flags": ["mer", "abandoned_checkout_rpr"], "summary": "Efficiency slipped below target after the code ended.",
        "recommendation": {"kind": "non_discount_test", "text": "Test a care-guide email in the abandoned checkout flow.",
                           "why": "The saved rule asks for a test without a discount first."},
        "rules_applied": ["rule-abc123"]}
IDS = {m["id"] for m in DATA["metrics"]}


def test_validator_accepts_good():
    assert validate(GOOD, IDS, {"rule-abc123"}, {"Ostra Linen", "Frederic"}) == []


@pytest.mark.parametrize("mutate,expect", [
    (lambda d: d["recommendation"].update(text="MER fell to 3.4x, test a care guide."), "digit"),
    (lambda d: d["recommendation"].update(why="Down twenty percent, so act; CAC is €46."), "currency"),
    (lambda d: d.update(summary="Frederic asked for this on Monday."), "name"),
    (lambda d: d.update(summary="Ostra Linen is slipping."), "name"),
    (lambda d: d.update(rules_applied=["rule-abc123", "rule-ffffff"]), "not given"),
    (lambda d: d.update(flags=["mer", "roas"]), "unknown metric"),
    (lambda d: d["recommendation"].update(kind="flash_sale"), "kind"),
    (lambda d: d.update(summary=""), "empty"),
])
def test_validator_rejects_wrong(mutate, expect):
    d = json.loads(json.dumps(GOOD))
    mutate(d)
    errs = validate(d, IDS, {"rule-abc123"}, {"Ostra Linen", "Frederic"})
    assert errs and any(expect in e for e in errs), errs


def test_validator_rejects_removed_rule_id():
    # the run was given no rules (the rule was removed before it); citing the old id is refused
    errs = validate(GOOD, IDS, set(), {"Ostra Linen"})
    assert any("not given" in e for e in errs)


def test_extract_json_from_fenced_reply():
    assert extract_json('Here:\n```json\n{"a": 1}\n```')["a"] == 1
    with pytest.raises(ValueError):
        extract_json("no json here")


# engine and billing guard
def test_child_env_drops_api_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert "ANTHROPIC_API_KEY" not in briefing.child_env()


def test_refuses_api_key_auth(monkeypatch):
    class R:
        stdout = json.dumps({"loggedIn": True, "authMethod": "api_key", "apiProvider": "firstParty"})
    monkeypatch.setattr(briefing.subprocess, "run", lambda *a, **k: R())
    with pytest.raises(SystemExit):
        briefing.auth_check({})


def test_cli_dry_run_and_bad_args(tmp_path, capsys):
    assert briefing.main(["--state", str(tmp_path), "--data", str(ROOT / "data" / "ostra-linen-week49.json"), "--dry-run"]) == 0
    assert "(no rules yet)" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        briefing.main(["--state", str(tmp_path), "--data", "missing.json", "--dry-run"])
    with pytest.raises(SystemExit):
        briefing.main(["--state", str(tmp_path)])


# connector over HTTP: the fixed key is required
def test_bearer_key_blocks_wrong_key():
    seen = []

    async def app(scope, receive, send):
        seen.append(scope["path"])
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    wrapped = BearerKey(app, "k" * 32)

    async def call(auth):
        sent = []
        headers = [(b"authorization", auth)] if auth is not None else []

        async def send(m):
            sent.append(m)

        await wrapped({"type": "http", "path": "/mcp", "headers": headers}, None, send)
        return sent[0]["status"]

    assert asyncio.run(call(None)) == 401
    assert asyncio.run(call(b"Bearer wrong")) == 401
    assert asyncio.run(call(b"Bearer " + b"k" * 32)) == 200
    assert seen == ["/mcp"]


# production backend: request shapes, no network
def test_managed_backend_requests():
    calls = []

    class Resp:
        def __init__(self, body):
            self.body = json.dumps(body).encode()

        def read(self):
            return self.body

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def opener(req):
        calls.append((req.get_method(), req.full_url, dict(req.header_items()), req.data))
        if req.get_method() == "GET":
            return Resp({"data": []})
        return Resp({"id": "mem_1", "path": "/x.md"})

    s = ManagedMemoryStore("memstore_abc", api_key="sk-test", opener=opener)
    s.create("/ostra-linen/morning-briefing/rule-1.md", "# rule-1\n", "Frederic")
    method, url, headers, body = calls[-1]
    assert method == "POST" and url == "https://api.anthropic.com/v1/memory_stores/memstore_abc/memories"
    assert headers["Anthropic-beta"] == "agent-memory-2026-07-22"
    assert "managed-agents" not in headers["Anthropic-beta"]
    assert json.loads(body) == {"path": "/ostra-linen/morning-briefing/rule-1.md", "content": "# rule-1\n"}


def test_brand_display_name_accepted(state):
    # recorded in feedback-1: Claude first asked for brand="Ostra Linen", which found nothing at the time
    book = Rulebook(state)
    assert book.latest_briefing(brand="Ostra Linen")["run_id"] == "run-001"
    res = book.remember_feedback(RULE, "Frederic", brand="ostra linen", agent="morning-briefing", output="recommendation")
    assert res["status"] == "active" and res["scope"]["brand"] == "ostra-linen"
