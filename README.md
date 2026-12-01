# A daily agent your team corrects in plain words

A morning briefing agent for **Ostra Linen, a made-up Belgian linen brand** (all numbers fictional).
Run 1 recommended a discount code. One correction, typed in Dutch, was saved as a rule through a
small connector. Run 2 (same numbers, new session) and Run 3 (next week's numbers, nobody repeats
the note) were given that rule and followed it.

Page: https://theaipipe.com/demos/landing-daily-agent/

**What is real here, and what is not**

| | |
|---|---|
| Ran for real | Three briefings by Claude Code `claude -p` (claude-sonnet-5-5), signed in with a Claude subscription. The rulebook connector (MCP server), called by Claude Code over HTTP with a bearer key. The tests below. |
| Not run | Managed Agents. `managed-agents/` holds the agent, the weekday 07:30 Europe/Brussels schedule and the read-only memory store, ready to apply, never executed (it needs an API key). These recordings are not Managed Agents runs. |
| Not installed | The connector in Claude chat. The steps are below; this demo did not do them. |
| Scope | Every correction came from one Claude account (Frederic's). A colleague's account was not tested. |

"Learning" here means one thing: a saved preference is given to later runs. Three runs are
examples, not a reliability measure.

## How it fits together

```
your team in Claude chat ──calls──> rulebook connector ──writes──> "Rulebook" memory store
                                          │                                │ mounted read_only
                                          └─ no scope yet ─> "Rulebook inbox" store (never mounted)
schedule 30 7 * * 1-5 Europe/Brussels ──starts──> Managed Agent session (reads rules, cannot write)
```

| Folder | What it is |
|---|---|
| `rulebook/store.py` | Local stand-in for a memory store: one text file per memory, create never overwrites, `content_sha256` precondition on update, a version line for every change, `read_only` handles reject writes. |
| `rulebook/rules.py` | Rule logic. A rule has a scope (agent, brand, output), a date, a declared author, how the author was identified, a status. No complete scope: the note goes to the inbox store as `pending` and a question comes back. |
| `connector/server.py` | The MCP server: `get_latest_briefing`, `show_rules`, `remember_feedback`, `remove_rule`. stdio, or streamable HTTP with a fixed bearer key. |
| `connector/managed_backend.py` | The same store interface over the Managed Agents memory API, for production. Not executed. |
| `agent/briefing.py` | One run of the daily agent: a new `claude -p` session with no tools and no history, given the active rules read-only. Its reply is JSON; `agent/validator.py` rejects digits, currency, names and unknown ids in the model's free text, because the page prints numbers and names from the data itself. |
| `managed-agents/` | `morning-briefing.agent.md` and `ostra-linen.deployment.md` (for `ant apply`), `setup.sh` (memory stores). |
| `criteria/` | What Run 2 and Run 3 had to satisfy, committed before they ran (see `git log`). |
| `recordings/` | Every prompt, output, rule file, version log and cleaned transcript. `recordings/discarded/` holds a first Run 1 made with an earlier version of the fictional data: it already recommended a test without a discount, so the correction would have shown nothing; the data was changed and Run 1 recorded again. |

## Try it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q                       # 39 tests
.venv/bin/python scripts/smoke_connector.py recordings/state   # starts the connector over stdio, lists tools, calls show_rules
.venv/bin/python -m agent.briefing --state /tmp/rulebook-try --data data/ostra-linen-week49.json --dry-run   # prints the prompt, calls nothing
```

A real run uses your own Claude Code login (subscription). The script removes `ANTHROPIC_API_KEY`
from the child environment and refuses to run unless `claude auth status` reports `claude.ai`:

```bash
unset ANTHROPIC_API_KEY
.venv/bin/python -m agent.briefing --state /tmp/rulebook-try --data data/ostra-linen-week49.json
```

Connector over HTTP (what a Claude chat connector calls), local only:

```bash
export RULEBOOK_CONNECTOR_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
.venv/bin/python -m connector.server --state /tmp/rulebook-try --http --port 8791
# without the header every request gets 401
```

## How the recordings were made (1 Dec 2026)

1. `python -m agent.briefing --state recordings/state --data data/ostra-linen-week49.json` gave `run-001`.
2. The connector ran over HTTP on 127.0.0.1 with a bearer key. The Dutch note in
   `recordings/feedback-1/note.txt` was sent to `claude -p --model sonnet --tools "" --mcp-config <http config with Authorization header> --strict-mcp-config --setting-sources "" --no-session-persistence --allowedTools mcp__rulebook__...`.
   Claude called `get_latest_briefing` (first with `brand="Ostra Linen"`, which found nothing at the
   time; the connector now accepts the display name too), then `remember_feedback` with `run_id=run-001`.
3. Same command as step 1: `run-002`. 4. A second note without a scope (`recordings/feedback-2`):
   Claude asked which brands it was for and saved nothing. 5. `--data data/ostra-linen-week50.json`: `run-003`.

`scripts/clean_transcript.py` keeps the engine line (model, `apiKeySource: none`), the tool calls,
their results and the final reply, and drops local paths and session ids.

## Install in Claude chat (not done in this demo)

Checked against Claude's help article on custom connectors, 1 Dec 2026.

1. Host `connector/server.py --http` behind HTTPS on port 443, reachable from Anthropic's IP ranges
   (connections come from Anthropic's cloud, not from your laptop). Swap the local stores for
   `ManagedMemoryStore` with your two store ids.
2. Pro or Max: Customize > Connectors > Add > Add custom connector. Team or Enterprise: an Owner or
   Primary Owner adds it in Organization settings > Connectors (Add, Custom, Web); members then click Connect.
3. Name it "Rulebook", paste the URL, add the request header `Authorization: Bearer <key>`, choose "No sign in".
4. With one shared key the server cannot tell who is typing: rules record the declared author and
   `identified_by: shared key`. Per-person sign-in is a session 2 decision.

## Managed Agents (configuration only, not run)

Read on 1 Dec 2026 in the Managed Agents docs (scheduled deployments, memory, define your agent):
deployments take a cron `expression` and an IANA `timezone` with wall-clock matching (avoid 1 to 3 AM
local), add up to 9 minutes of jitter, and can be run by hand (`ant beta:deployments run`); failed
triggers appear as deployment runs with an error. Memory stores mount under `/mnt/memory/`;
`access: read_only` rejects writes; every change creates a version; past versions may be deleted after
30 days, so export them if you need a longer log. Memory store calls use only the
`agent-memory-2026-07-22` beta header. `setup.sh` follows those pages; the field names `data` and `id`
in list responses (used by `managed_backend.py`) come from the SDK examples and were not checked
against a live account.

Plan B, if you leave Managed Agents: a Cloudflare cron and a key-value store replace the schedule
and the stores; the connector stays.

---
Frederic de Lavenne de Choulot, The AI Pipe. 15 minutes to talk it through: https://cal.theaipipe.com
