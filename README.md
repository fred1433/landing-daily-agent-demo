# A morning briefing agent, corrected in plain words

A morning briefing agent for **Ostra Linen, a made-up Belgian linen brand** (all numbers fictional),
deployed on Claude Managed Agents with a weekday 07:30 Europe/Brussels schedule. Run A recommended a
discount code. One correction, typed in Dutch, was saved as a rule in a memory store through a small
connector. Run B, a fresh session on the same numbers, read the rule from its read-only mount and
proposed a test without a discount.

Page: https://theaipipe.com/demos/landing-daily-agent/

**What is real here, and what is not**

| | |
|---|---|
| Ran on Managed Agents (1 Dec 2026) | One environment, two memory stores, one agent (`claude-haiku-5-5`), one scheduled deployment (`30 7 * * 1-5`, `Europe/Brussels`), paused right after creation so the schedule never fired. Two manual runs of that deployment (Run A, Run B) and one read-only check session, each with a one-cent budget. Then everything archived and read back. API records in `recordings/managed/`. |
| Ran in Claude Code | The correction: the Dutch note was typed into Claude Code (`claude -p`, signed in with a Claude subscription, no API key in its environment), which called the rulebook connector over HTTP on 127.0.0.1. The connector read Run A and wrote the rule through the Managed Agents API. |
| Not installed | The connector in Claude chat. It needs the server on public HTTPS; the steps are below. |
| Scope | Every correction came from one Claude account (Frederic's). A colleague's account was not tested. |
| Spend | About $0.005 at list prices for the three sessions (`recordings/managed/costs.json`); the API reports 0 cents for each, rounded to the cent. |

"Learning" here means one thing: a saved preference is given to later runs. Two runs are an example,
not a reliability measure.

## How it fits together

```
someone on the team, in Claude ──calls──> rulebook connector ──writes──> "Rulebook" memory store
                                              │      ▲                          │ mounted read_only
                                              │      └── reads the latest briefing (deployment runs, session events)
                                              └─ scope incomplete ─> "Rulebook inbox" store (never mounted; show_rules lists it)
deployment 30 7 * * 1-5 Europe/Brussels ──starts──> fresh session: reads the rules, writes the briefing JSON
```

| Folder | What it is |
|---|---|
| `managed-agents/record.py` | The script that made the Managed Agents recordings, step by step (setup, run A, correct, run B, probe, teardown, costs). |
| `managed-agents/system_prompt.md` | The agent's instructions: read every rule file on the mount, answer with one JSON object. |
| `connector/server.py` | The MCP server: `get_latest_briefing`, `show_rules`, `remember_feedback`, `remove_rule`. stdio, or streamable HTTP with a fixed bearer key. `--managed` uses the memory stores and the deployment's runs over the API. |
| `connector/managed_backend.py` | `ManagedMemoryStore` (memory store API, follows `next_page`, `view=full`) and `ManagedRuns` (the latest briefing: deployment runs, then the session's last `agent.message`). |
| `rulebook/rules.py` | Rule logic. A rule has a scope (agent, brand, output), a date, a declared author, how the author was identified, a status. Incomplete scope: the note waits in the inbox store as `pending` and a question comes back. |
| `rulebook/store.py` | Local stand-in for a memory store, used by the tests and the Claude Code runner: create never overwrites and leaves nothing behind if the write fails, `content_sha256` precondition on update, a version line for every change, `read_only` handles reject writes. |
| `agent/briefing.py`, `agent/validator.py` | The earlier Claude Code runner (`claude -p`, subscription) and the validator used for every run: it rejects digits, currency, names and unknown ids in the model's free text, because the page prints numbers and names from the data itself. |
| `recordings/managed/` | The Managed Agents recordings: API responses (keys, workspace and organisation fields removed), session events, the connector transcript, memory versions, costs, archive read-back. |
| `recordings/state/`, `recordings/feedback-*` | Earlier recordings of the same loop with Claude Code and local stores (three runs and two notes). `claude_result.json` there shows `costUSD` with `costBasis: list`: a list-price equivalent computed by Claude Code, not billed (the runs used a subscription). |

What the recordings show (`recordings/managed/`):

- `01-setup/deployment_created.json`: `schedule.upcoming_runs_at` (06:30 UTC, that is 07:30 in Brussels), then `deployment_paused.json` with `paused_reason: manual`.
- `run-A/`: `trigger_context.type: manual`, the session's events (the agent lists `/mnt/memory/rulebook/ostra-linen/morning-briefing/`, which does not exist yet), the briefing (a promotion).
- `correction/`: Claude Code called `get_latest_briefing` (it returned Run A's deployment run) then `remember_feedback`; the memory store now holds `rule-1037e6.md`, version `memver_...`, `created_by: api_actor`.
- `run-B/`: same deployment, same message, fresh session; the agent reads `rule-1037e6.md` and recommends a test without a discount. Its `why` field names the brand (the rule's sentence carried it), so the validator rejected that field and the page does not print it. The connector now asks for rule sentences without the brand name.
- `probe/`: a session of the same agent asked to write `write-check.md` into the rulebook: `dd: failed to open '/mnt/memory/rulebook/write-check.md': Read-only file system`.
- `99-teardown/`: every resource archived; `GET /v1/deployments` lists none that are not archived; `upcoming_runs_at` is empty and `last_run_at` is null (the schedule never fired).

## Try it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest -q                       # 55 tests, no network
.venv/bin/python scripts/smoke_connector.py recordings/state   # starts the connector over stdio, lists tools, calls show_rules
.venv/bin/python -m agent.briefing --state /tmp/rulebook-try --data data/ostra-linen-week49.json --dry-run   # prints the prompt, calls nothing
```

Local run with Claude Code on your own subscription. The script removes `ANTHROPIC_API_KEY` from the
child environment and refuses to run unless `claude auth status` reports `claude.ai`:

```bash
.venv/bin/python -m agent.briefing --state /tmp/rulebook-try --data data/ostra-linen-week49.json
```

Connector over HTTP, local stores (what a Claude chat connector calls):

```bash
export RULEBOOK_CONNECTOR_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
.venv/bin/python -m connector.server --state /tmp/rulebook-try --http --port 8791
# without the header every request gets 401
```

Connector on Managed Agents (your stores and deployment):

```bash
export ANTHROPIC_API_KEY=... RULEBOOK_STORE_ID=memstore_... INBOX_STORE_ID=memstore_...
.venv/bin/python -m connector.server --managed --deployment depl_...:morning-briefing:ostra-linen --http --port 8791
```

## Reproduce the Managed Agents recording

Needs a Claude Console API key; it bills API usage (about half a cent here). Each step refuses to run
twice. The script never prints or writes the key.

```bash
export ANTHROPIC_API_KEY=...
python managed-agents/record.py setup      # environment, two stores, agent, deployment, then pause
python managed-agents/record.py run A      # manual run of the paused deployment
python managed-agents/record.py correct    # the Dutch note through Claude Code and the connector
python managed-agents/record.py run B
python managed-agents/record.py probe      # one write attempt on the read-only mount
python managed-agents/record.py teardown   # archive everything and read it back
python managed-agents/record.py costs
python scripts/export_page_data.py         # rebuilds site/demo-data.js
```

Read on 1 Dec 2026 in the Managed Agents docs (scheduled deployments, memory, budgets): deployments
take a cron `expression` and an IANA `timezone`, may start up to 9 minutes late, can be paused (manual
runs still allowed) and archived (terminal). Memory stores mount under `/mnt/memory/<name>/`;
`access: read_only` is enforced at the filesystem level; every change creates a version; past versions
may be deleted after 30 days. Memory store calls send only the `agent-memory-2026-07-22` beta header.
A session budget is in US cents (`"1"` is one cent) and counts model tokens at list prices plus $0.08
per hour of running time.

## Install in Claude chat (not done in this demo)

Checked against Claude's help articles on custom connectors, 1 Dec 2026.

1. Host `connector/server.py --managed --http` behind HTTPS on port 443, reachable from Anthropic's IP
   ranges (connections come from Anthropic's cloud, not from your laptop).
2. Pro or Max: Customize > Connectors > Add custom connector. Team or Enterprise: an Owner or Primary
   Owner adds it for the organisation; members then connect.
3. Name it "Rulebook", paste the URL, add the request header `Authorization: Bearer <key>`, choose
   "No sign-in". Request-header authentication is in beta for a limited set of organisations; if the
   dialog has no "Request headers" section, use sign-in (OAuth) instead.
4. With one shared key the server cannot tell who is typing: rules record the declared author and
   `identified_by: shared key`. Per-person sign-in is a decision for the second step.

Plan B, if you leave Managed Agents: a Cloudflare cron and a key-value store replace the schedule
and the stores; the connector stays.

---
Frederic de Lavenne de Choulot, The AI Pipe. 15 minutes to talk it through: https://cal.theaipipe.com
