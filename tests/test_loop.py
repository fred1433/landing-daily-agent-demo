"""Tests that try to break the loop. Run: .venv/bin/python -m pytest -q"""
from __future__ import annotations

import asyncio
import os
import urllib.parse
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
    import importlib.util
    spec = importlib.util.spec_from_file_location("record", ROOT / "managed-agents" / "record.py")
    rec = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rec)
    assert rec.SCHEDULE == {"type": "cron", "expression": "30 7 * * 1-5", "timezone": "Europe/Brussels"}
    assert rec.BUDGET["max_list_cost"] == {"amount": "1", "currency": "USD"}
    src = (ROOT / "managed-agents" / "record.py").read_text()
    assert src.count('"access": "read_only"') == 2 and "read_write" not in src
    recorded = ROOT / "recordings" / "managed" / "01-setup" / "deployment_created.json"
    if recorded.is_file():  # what the API actually stored
        dep = json.loads(recorded.read_text())
        assert [r["access"] for r in dep["resources"]] == ["read_only"]
        assert dep["schedule"]["timezone"] == "Europe/Brussels"


# duplicates, scope errors, concurrency
def test_duplicate_is_not_saved_twice(state):
    book = Rulebook(state)
    a = book.remember_feedback(RULE, "Frederic", run_id="run-001", output="recommendation")
    b = book.remember_feedback("  for this brand,  recommend a NON-discount test before suggesting a promotion ", "Sam",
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


# ---------- correction pass, 1 Dec 2026: dedup, failed writes, pending notes, pagination, managed runs ----------
import errno
import io
import unicodedata
import urllib.error

from connector.managed_backend import ManagedRuns
from connector.server import managed_book
from rulebook.rules import note_id_for, rule_id_for


@pytest.mark.parametrize("a,b", [
    ("Discount must stay < 10%", "Discount must stay > 10%"),
    ("Не предлагать скидку", "Предлагать скидку сразу"),
    ("Never mention free shipping", "Never mention free shipping!"),
])
def test_dedup_keeps_rules_that_differ(state, a, b):
    book = Rulebook(state)
    ra = book.remember_feedback(a, "Frederic", run_id="run-001", output="recommendation")
    rb = book.remember_feedback(b, "Frederic", run_id="run-001", output="recommendation")
    assert ra["status"] == rb["status"] == "active" and ra["rule_id"] != rb["rule_id"]
    assert len(rules_for_run(state, "morning-briefing", "ostra-linen")) == 2


def test_dedup_same_rule_in_two_unicode_forms(state):
    composed = "Pas de remise pour la clientèle fidèle"
    decomposed = unicodedata.normalize("NFD", composed.upper())
    assert composed != decomposed
    book = Rulebook(state)
    assert book.remember_feedback(composed, "A", run_id="run-001", output="recommendation")["status"] == "active"
    assert book.remember_feedback(decomposed + ".", "B", run_id="run-001", output="recommendation")["status"] == "duplicate"


def test_failed_write_leaves_no_file_and_retry_saves(state, monkeypatch):
    book = Rulebook(state)
    real = os.fsync
    calls = {"n": 0}

    def disk_full(fd):
        calls["n"] += 1
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(os, "fsync", disk_full)
    with pytest.raises(OSError):
        book.remember_feedback(RULE, "Frederic", run_id="run-001", output="recommendation")
    assert calls["n"] == 1
    files = [f for f in (state / "stores" / "rulebook" / "memories").rglob("*") if f.is_file()]
    assert files == []  # neither the rule nor a temporary file
    assert book.show_rules()["active"] == [] and book.active.versions() == []
    monkeypatch.setattr(os, "fsync", real)
    again = book.remember_feedback(RULE, "Frederic", run_id="run-001", output="recommendation")
    assert again["status"] == "active"  # not a false "already active"
    assert [r["id"] for r in rules_for_run(state, "morning-briefing", "ostra-linen")] == [again["rule_id"]]


def test_pending_note_purged_when_rule_already_active(state):
    book = Rulebook(state)
    book.remember_feedback(RULE, "Frederic", run_id="run-001", output="recommendation")
    p = book.remember_feedback(RULE, "Sam", brand="ostra-linen")  # agent and output missing
    assert p["status"] == "pending" and len(book.show_rules()["pending"]) == 1
    c = book.remember_feedback(RULE, "Sam", brand="ostra-linen", agent="morning-briefing", output="recommendation",
                               pending_rule_id=p["rule_id"])
    assert c["status"] == "duplicate"
    assert book.show_rules()["pending"] == []


def test_pending_note_purged_when_same_rule_saved_with_scope(state):
    book = Rulebook(state)
    p = book.remember_feedback(RULE, "Sam")  # nothing scoped
    assert p["rule_id"] == note_id_for(RULE)
    a = book.remember_feedback(RULE, "Sam", run_id="run-001", output="recommendation")  # no pending_rule_id given
    assert a["status"] == "active" and book.show_rules()["pending"] == []


class FakeApi:
    """A stand-in for api.anthropic.com: memory stores (pages of 20, cursor next_page) and deployment runs."""

    def __init__(self, memories=None, runs=None, events=None):
        self.memories = {m["id"]: m for m in (memories or [])}
        self.runs = runs or []
        self.events = events or {}
        self.calls = []

    def __call__(self, req):
        method, url = req.get_method(), req.full_url
        self.calls.append((method, url, dict(req.header_items())))
        path, _, qs = url.partition("?")
        q = dict(urllib.parse.parse_qsl(qs))
        path = path.replace("https://api.anthropic.com", "")
        if "/memories" in path:
            tail = path.split("/memories", 1)[1]
            if method == "GET" and not tail:
                items = sorted((m for m in self.memories.values() if m["path"].startswith(q.get("path_prefix", "/"))),
                               key=lambda m: m["path"])
                start = int(q.get("page") or 0)
                page = items[start:start + 20]
                nxt = str(start + 20) if start + 20 < len(items) else None
                body = [dict(m, content=m["content"] if q.get("view") == "full" else None) for m in page]
                return Resp({"data": body, "next_page": nxt})
            if method == "POST" and not tail:
                data = json.loads(req.data)
                if any(m["path"] == data["path"] for m in self.memories.values()):
                    raise urllib.error.HTTPError(url, 409, "conflict", {}, io.BytesIO(b'{"type":"memory_path_conflict_error"}'))
                mid = f"mem_{len(self.memories) + 1:03d}"
                self.memories[mid] = {"type": "memory", "id": mid, "path": data["path"], "content": data["content"],
                                      "content_sha256": "x"}
                return Resp(self.memories[mid])
            mid = tail.strip("/")
            if mid not in self.memories:
                raise urllib.error.HTTPError(url, 404, "not found", {}, io.BytesIO(b"{}"))
            if method == "DELETE":
                del self.memories[mid]
                return Resp({})
            return Resp(self.memories[mid])
        if path == "/v1/deployment_runs":
            return Resp({"data": [r for r in self.runs if r["deployment_id"] == q["deployment_id"]], "next_page": None})
        if path.startswith("/v1/deployment_runs/"):
            rid = path.rsplit("/", 1)[1]
            for r in self.runs:
                if r["id"] == rid:
                    return Resp(r)
            raise urllib.error.HTTPError(url, 404, "not found", {}, io.BytesIO(b"{}"))
        if path.startswith("/v1/sessions/") and path.endswith("/events"):
            return Resp({"data": self.events.get(path.split("/")[3], []), "next_page": None})
        raise AssertionError(f"unexpected call {method} {url}")


class Resp:
    def __init__(self, body):
        self.body = json.dumps(body).encode()

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def mem(i):
    rid = f"rule-{i:06d}"
    return {"type": "memory", "id": f"m{i}", "path": f"/ostra-linen/morning-briefing/{rid}.md",
            "content": f"# {rid}\nrule: rule number {i}\nstatus: active\n", "content_sha256": "x"}


def test_managed_store_follows_pages():
    api = FakeApi(memories=[mem(i) for i in range(25)])
    store = ManagedMemoryStore("memstore_x", api_key="sk-test", opener=api)
    assert len(store.list("/")) == 25
    assert len(api.calls) == 2  # two pages, content included: no per-memory GET
    book = Rulebook(None, active=store, inbox=ManagedMemoryStore("memstore_in", api_key="sk-test", opener=api),
                    runs=ManagedRuns({}, api_key="sk-test", opener=api))
    assert book.remove_rule("rule-000018", "Frederic")["status"] == "removed"
    assert "m18" not in api.memories and len(api.memories) == 24
    assert all(h["Anthropic-beta"] == "agent-memory-2026-07-22" for _, _, h in api.calls)


def test_managed_store_conflict_is_a_duplicate():
    api = FakeApi()
    store = ManagedMemoryStore("memstore_x", api_key="sk-test", opener=api)
    runs = ManagedRuns({"depl_1": {"agent": "morning-briefing", "brand": "ostra-linen"}}, api_key="sk-test", opener=api)
    api.runs = [{"id": "drun_1", "deployment_id": "depl_1", "session_id": "sesn_1", "created_at": "2026-12-01T13:00:00Z"}]
    book = Rulebook(None, active=store, inbox=ManagedMemoryStore("memstore_in", api_key="sk-test", opener=api), runs=runs)
    a = book.remember_feedback(RULE, "Frederic", run_id="drun_1", output="recommendation")
    b = book.remember_feedback(RULE, "Frederic", run_id="drun_1", output="recommendation")
    assert a["status"] == "active" and b["status"] == "duplicate" and len(api.memories) == 1
    with pytest.raises(ScopeError):
        book.remember_feedback(RULE, "Frederic", run_id="drun_404", output="recommendation")
    with pytest.raises(ScopeError):
        book.remember_feedback(RULE, "Frederic", run_id="../etc", output="recommendation")


def briefing_msg(kind, ts):
    out = {"flags": ["mer"], "summary": "Fell.", "recommendation": {"kind": kind, "text": "Do it.", "why": "Because."},
           "rules_applied": []}
    return [{"type": "agent.tool_use", "name": "bash"},
            {"type": "agent.message", "processed_at": ts, "content": [{"type": "text", "text": "```json\n" + json.dumps(out) + "\n```"}]}]


def test_managed_latest_briefing_skips_failed_and_invalid_runs():
    api = FakeApi(runs=[
        {"id": "drun_old", "deployment_id": "depl_1", "session_id": "sesn_old", "created_at": "2026-12-01T06:31:00Z"},
        {"id": "drun_bad", "deployment_id": "depl_1", "session_id": "sesn_bad", "created_at": "2026-12-02T06:31:00Z"},
        {"id": "drun_err", "deployment_id": "depl_1", "session_id": None, "created_at": "2026-12-03T06:31:00Z",
         "error": {"type": "session_rate_limited_error"}},
        {"id": "drun_other", "deployment_id": "depl_2", "session_id": "sesn_o", "created_at": "2026-12-04T06:31:00Z"},
    ], events={"sesn_old": briefing_msg("promotion", "2026-12-01T06:33:00Z"),
               "sesn_bad": [{"type": "agent.message", "content": [{"type": "text", "text": "I could not finish."}]}],
               "sesn_o": briefing_msg("hold", "2026-12-04T06:33:00Z")})
    runs = ManagedRuns({"depl_1": {"agent": "morning-briefing", "brand": "ostra-linen"}}, api_key="sk-test", opener=api)
    got = runs.latest("morning-briefing", "ostra-linen")
    assert got["status"] == "ok" and got["run_id"] == "drun_old" and "promotion" in got["briefing"]
    assert runs.latest(None, "some-other-brand")["status"] == "empty"
    assert runs.meta("drun_other") is None  # a deployment this connector was not given
    assert runs.meta("drun_old")["brand"] == "ostra-linen"
    assert all(h["Anthropic-beta"] == "managed-agents-2026-04-01" for _, _, h in api.calls)


def test_managed_mode_refuses_without_ids(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "RULEBOOK_STORE_ID", "INBOX_STORE_ID"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY"):
        managed_book(["depl_1:morning-briefing:ostra-linen"], "shared key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("RULEBOOK_STORE_ID", "memstore_a")
    monkeypatch.setenv("INBOX_STORE_ID", "memstore_b")
    with pytest.raises(SystemExit, match="depl_"):
        managed_book(["morning-briefing:ostra-linen"], "shared key")
    with pytest.raises(SystemExit, match="at least one"):
        managed_book([], "shared key")


def test_server_cli_needs_state_or_managed(capsys):
    from connector import server
    with pytest.raises(SystemExit):
        server.main([])
    assert "--state is required" in capsys.readouterr().err


def test_recorded_message_carries_data_not_rules():
    import importlib.util
    spec = importlib.util.spec_from_file_location("record", ROOT / "managed-agents" / "record.py")
    rec = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rec)
    text = rec.message_text()
    assert all(m["id"] in text for m in DATA["metrics"]) and "Brand id: ostra-linen" in text
    assert "rule-" not in text and "non-discount" not in text.lower()
    assert rule_id_for("morning-briefing", "ostra-linen", "recommendation", RULE).startswith("rule-")


def test_clean_strips_keys_and_workspace():
    import importlib.util
    spec = importlib.util.spec_from_file_location("record", ROOT / "managed-agents" / "record.py")
    rec = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rec)
    got = rec.clean({"id": "sesn_1", "workspace_id": "wrkspc_1", "created_by": {"type": "api_actor", "api_key_id": "apikey_1"},
                     "x": ["sk-ant-api03-secret"], "organization_id": "org"})
    assert got == {"id": "sesn_1", "created_by": {"type": "api_actor"}, "x": ["[removed]"]}


MANAGED = ROOT / "recordings" / "managed"


@pytest.mark.skipif(not (MANAGED / "run-B" / "briefing.json").is_file(), reason="Managed Agents runs not recorded")
def test_recorded_managed_runs():
    a = json.loads((MANAGED / "run-A" / "briefing.json").read_text())
    b = json.loads((MANAGED / "run-B" / "briefing.json").read_text())
    crit = json.loads((ROOT / "criteria" / "run-002.json").read_text())
    assert a["rules_in_store_at_start"] == [] and a["briefing"]["recommendation"]["kind"] == "promotion"
    assert b["rules_in_store_at_start"] == ["rule-1037e6"] and b["briefing"]["rules_applied"] == ["rule-1037e6"]
    assert b["briefing"]["recommendation"]["kind"] not in crit["kind_must_not_be"]
    # what the page prints from Run B passes the validator; the field it withholds does not
    metric_ids = {m["id"] for m in DATA["metrics"]}
    out = b["briefing"]
    errs = validate(out, metric_ids, {"rule-1037e6"}, {"Ostra Linen", "Frederic"})
    assert errs == ["recommendation.why contains a name: Ostra Linen"]
    assert not any("recommendation.text" in e for e in errs)
    # same message for both runs: the deployment's initial event, not edited between runs
    ev_a = json.loads((MANAGED / "run-A" / "events.json").read_text())
    ev_b = json.loads((MANAGED / "run-B" / "events.json").read_text())
    first = lambda ev: [e for e in ev if e["type"] == "user.message"][0]["content"]
    assert first(ev_a) == first(ev_b)
    probe = json.loads((MANAGED / "probe" / "events.json").read_text())
    results = [e for e in probe if e["type"] == "agent.tool_result"]
    assert results and results[0]["is_error"] and "Read-only file system" in results[0]["content"][0]["text"]
    back = json.loads((MANAGED / "99-teardown" / "read_back.json").read_text())
    for k in ("deployment", "agent", "environment", "rulebook_store", "inbox_store", "session_A", "session_B", "session_probe"):
        assert back[k]["archived_at"], k
    assert back["deployment"]["schedule"]["upcoming_runs_at"] == [] and back["deployment"]["schedule"]["last_run_at"] is None
    listing = json.loads((MANAGED / "99-teardown" / "deployments_list.json").read_text())
    assert listing["GET /v1/deployments (default, archived excluded)"] == []


def test_recordings_hold_no_secret():
    for f in MANAGED.rglob("*.json"):
        t = f.read_text()
        assert "sk-ant" not in t and "api_key_id" not in t and "wrkspc_" not in t, f
