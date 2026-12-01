---
name: Ostra Linen morning briefing
agent: ${AGENT_ID}
environment_id: ${ENVIRONMENT_ID}
schedule:
  type: cron
  expression: "30 7 * * 1-5"
  timezone: Europe/Brussels
budget:
  type: limit
  max_list_cost:
    amount: "50"
    currency: USD
resources:
  - type: memory_store
    memory_store_id: ${RULEBOOK_STORE_ID}
    access: read_only
    instructions: Agency rulebook. One file per rule, under <brand>/<agent>/. Read before writing the briefing. Read-only for you.
---

Write today's morning briefing for brand ostra-linen, from the last seven days of numbers your data tools return.
