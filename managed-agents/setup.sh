#!/usr/bin/env bash
# Creates the two memory stores, the agent and the scheduled deployment.
# NOT run for this demo: it needs an API key and bills API usage.
# Every call below is copied from the Managed Agents docs read on 2026-12-01.
set -euo pipefail
: "${ANTHROPIC_API_KEY:?set an API key from your Claude Console organisation}"
: "${ENVIRONMENT_ID:?id of an existing cloud environment}"

mem_headers=(-H "x-api-key: $ANTHROPIC_API_KEY" -H "anthropic-version: 2026-10-21" -H "anthropic-beta: agent-memory-2026-07-22" -H "content-type: application/json")

create_store() {
  curl -fsS https://api.anthropic.com/v1/memory_stores "${mem_headers[@]}" \
    -d "{\"name\": \"$1\", \"description\": \"$2\"}" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])'
}

# Stores are created once; on a second run, export the two ids printed the first time.
RULEBOOK_STORE_ID=${RULEBOOK_STORE_ID:-$(create_store "Rulebook" "Active team rules for the daily agents. Written only by the rulebook connector.")}
INBOX_STORE_ID=${INBOX_STORE_ID:-$(create_store "Rulebook inbox" "Notes waiting for a scope. Never attached to an agent.")}
export RULEBOOK_STORE_ID INBOX_STORE_ID
echo "RULEBOOK_STORE_ID=$RULEBOOK_STORE_ID"
echo "INBOX_STORE_ID=$INBOX_STORE_ID"

# Agent: `ant apply` prints the id and records it in claude-lock.json.
ant apply managed-agents/morning-briefing.agent.md
echo "Copy the agent id printed above (agent_...), then:  export AGENT_ID=agent_..."
: "${AGENT_ID:?export AGENT_ID with the id printed by ant apply, then run this script again}"
export AGENT_ID

# Deployment: fill the ids, then apply.
envsubst < managed-agents/ostra-linen.deployment.md > /tmp/ostra-linen.deployment.md
ant apply /tmp/ostra-linen.deployment.md
echo "Check upcoming runs: ant beta:deployments retrieve   (schedule.upcoming_runs_at)"
echo "Trigger once now:    ant beta:deployments run --deployment-id <depl_...>"
