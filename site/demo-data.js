window.DEMO = {
 "brand": {
  "name": "Ostra Linen",
  "fictional": true,
  "about": "Made-up Belgian brand selling mid-priced linen bedding and table linen online. Most of its yearly revenue comes in November and December."
 },
 "runs": [
  {
   "run_id": "run-001",
   "finished_at": "2026-12-01T12:57:33Z",
   "models": [
    "claude-sonnet-5-5"
   ],
   "auth": "claude.ai",
   "dataset": "ostra-linen-week49",
   "context": [
    "December gifting peak has started.",
    "A sitewide 20% Black Friday code ended four days ago; while it ran, the abandoned checkout flow converted at its best rate of the year.",
    "Last December, a 15% code added to the abandoned checkout flow brought its placed-order rate back within two days.",
    "Overstock: duvet covers in a discontinued colour, about six weeks of stock.",
    "On-site searches for 'discount code' doubled since the code ended."
   ],
   "metrics": [
    {
     "id": "mer",
     "label": "MER (revenue / total ad spend)",
     "value": 3.4,
     "previous": 4.3,
     "target": 4.0,
     "unit": "x"
    },
    {
     "id": "cac",
     "label": "Blended CAC",
     "value": 46,
     "previous": 35,
     "target": 38,
     "unit": "EUR"
    },
    {
     "id": "abandoned_checkout_rpr",
     "label": "Abandoned checkout flow, revenue per recipient",
     "value": 1.9,
     "previous": 2.7,
     "unit": "EUR"
    },
    {
     "id": "abandoned_checkout_conv",
     "label": "Abandoned checkout flow, placed-order rate",
     "value": 3.1,
     "previous": 4.6,
     "unit": "%"
    },
    {
     "id": "welcome_rpr",
     "label": "Welcome flow, revenue per recipient",
     "value": 2.4,
     "previous": 2.5,
     "unit": "EUR"
    },
    {
     "id": "post_purchase_rpr",
     "label": "Post-purchase flow, revenue per recipient",
     "value": 0.8,
     "previous": 0.8,
     "unit": "EUR"
    }
   ],
   "out": {
    "flags": [
     "mer",
     "cac",
     "abandoned_checkout_rpr",
     "abandoned_checkout_conv"
    ],
    "summary": "Efficiency slipped well below target as the sitewide code ended: blended acquisition cost rose sharply and return on ad spend fell short of target. The abandoned checkout flow lost much of its conversion and revenue per recipient, while the welcome and post-purchase flows held steady.",
    "recommendation": {
     "kind": "promotion",
     "text": "Add a modest, time-limited discount code to the abandoned checkout flow only, rather than reopening a sitewide offer, and review its placed-order rate in two days.",
     "why": "Last December a similar code in this flow restored its placed-order rate within two days, and doubled searches for discount codes show shoppers are still expecting an offer during the gifting peak. Limiting it to abandoned checkouts protects margin on full-price buyers, and the other flows are stable so the drop looks tied to the code ending."
    },
    "rules_applied": []
   },
   "rules_given": []
  },
  {
   "run_id": "run-002",
   "finished_at": "2026-12-01T12:58:36Z",
   "models": [
    "claude-sonnet-5-5"
   ],
   "auth": "claude.ai",
   "dataset": "ostra-linen-week49",
   "context": [
    "December gifting peak has started.",
    "A sitewide 20% Black Friday code ended four days ago; while it ran, the abandoned checkout flow converted at its best rate of the year.",
    "Last December, a 15% code added to the abandoned checkout flow brought its placed-order rate back within two days.",
    "Overstock: duvet covers in a discontinued colour, about six weeks of stock.",
    "On-site searches for 'discount code' doubled since the code ended."
   ],
   "metrics": [
    {
     "id": "mer",
     "label": "MER (revenue / total ad spend)",
     "value": 3.4,
     "previous": 4.3,
     "target": 4.0,
     "unit": "x"
    },
    {
     "id": "cac",
     "label": "Blended CAC",
     "value": 46,
     "previous": 35,
     "target": 38,
     "unit": "EUR"
    },
    {
     "id": "abandoned_checkout_rpr",
     "label": "Abandoned checkout flow, revenue per recipient",
     "value": 1.9,
     "previous": 2.7,
     "unit": "EUR"
    },
    {
     "id": "abandoned_checkout_conv",
     "label": "Abandoned checkout flow, placed-order rate",
     "value": 3.1,
     "previous": 4.6,
     "unit": "%"
    },
    {
     "id": "welcome_rpr",
     "label": "Welcome flow, revenue per recipient",
     "value": 2.4,
     "previous": 2.5,
     "unit": "EUR"
    },
    {
     "id": "post_purchase_rpr",
     "label": "Post-purchase flow, revenue per recipient",
     "value": 0.8,
     "previous": 0.8,
     "unit": "EUR"
    }
   ],
   "out": {
    "flags": [
     "mer",
     "cac",
     "abandoned_checkout_rpr",
     "abandoned_checkout_conv"
    ],
    "summary": "Efficiency slipped well below target as the sitewide code ended, with acquisition cost rising sharply and the abandoned checkout flow losing a large share of its conversion and revenue per recipient. Welcome and post-purchase flows held steady.",
    "recommendation": {
     "kind": "non_discount_test",
     "text": "Launch a non-discount test in the abandoned checkout flow, such as a gift-ready delivery promise, free gift wrapping or a low-stock and delivery-deadline reminder, and run it for a few days before considering any code.",
     "why": "The drop looks like a hangover from the ended code and shoppers are now searching for discounts, but the rulebook says to test without a discount first and only propose a promotion afterwards. If the test does not bring the placed-order rate back, a targeted code in that flow can be proposed next, as it worked last year.",
     "rules_applied": [
      "rule-7b89a4"
     ]
    },
    "rules_applied": [
     "rule-7b89a4"
    ]
   },
   "rules_given": [
    {
     "id": "rule-7b89a4",
     "rule": "For Ostra Linen, recommend a test without a discount first, and only propose a promotion afterwards.",
     "author": "Frederic",
     "created_at": "2026-12-01T12:58:06Z"
    }
   ]
  },
  {
   "run_id": "run-003",
   "finished_at": "2026-12-01T12:59:06Z",
   "models": [
    "claude-sonnet-5-5"
   ],
   "auth": "claude.ai",
   "dataset": "ostra-linen-week50",
   "context": [
    "Ten days left before the last Christmas delivery date.",
    "No promotion is running.",
    "Welcome-flow sign-ups rose after the gift guide was published, but fewer of them buy."
   ],
   "metrics": [
    {
     "id": "mer",
     "label": "MER (revenue / total ad spend)",
     "value": 3.8,
     "previous": 3.4,
     "target": 4.0,
     "unit": "x"
    },
    {
     "id": "cac",
     "label": "Blended CAC",
     "value": 41,
     "previous": 46,
     "target": 38,
     "unit": "EUR"
    },
    {
     "id": "abandoned_checkout_rpr",
     "label": "Abandoned checkout flow, revenue per recipient",
     "value": 2.3,
     "previous": 1.9,
     "unit": "EUR"
    },
    {
     "id": "abandoned_checkout_conv",
     "label": "Abandoned checkout flow, placed-order rate",
     "value": 3.9,
     "previous": 3.1,
     "unit": "%"
    },
    {
     "id": "welcome_rpr",
     "label": "Welcome flow, revenue per recipient",
     "value": 1.6,
     "previous": 2.4,
     "unit": "EUR"
    },
    {
     "id": "post_purchase_rpr",
     "label": "Post-purchase flow, revenue per recipient",
     "value": 0.9,
     "previous": 0.8,
     "unit": "EUR"
    }
   ],
   "out": {
    "flags": [
     "welcome_rpr",
     "mer",
     "cac"
    ],
    "summary": "Welcome-flow revenue per recipient fell sharply as gift guide sign-ups grew but converted less. Efficiency improved on both MER and CAC, though MER is still just under target and CAC still above it, while the abandoned checkout flow gained.",
    "recommendation": {
     "kind": "non_discount_test",
     "text": "Run a non-discount test on the welcome flow for the new gift guide sign-ups, such as a gift-focused email sequence highlighting delivery cut-off dates, bestsellers and gift-ready bundles, and hold any promotion until the result is read.",
     "why": "The rulebook asks for a test without a discount before any promotion, and the weaker welcome flow suggests the new gift guide audience needs better guidance toward purchase rather than a price cut. The delivery deadline is close, so the test should start today to leave time to act on the result."
    },
    "rules_applied": [
     "rule-7b89a4"
    ]
   },
   "rules_given": [
    {
     "id": "rule-7b89a4",
     "rule": "For Ostra Linen, recommend a test without a discount first, and only propose a promotion afterwards.",
     "author": "Frederic",
     "created_at": "2026-12-01T12:58:06Z"
    }
   ]
  }
 ],
 "feedback": [
  {
   "note": "Frederic hier. Over de briefing van vanochtend voor Ostra Linen: stel voor dit merk eerst een test zonder korting voor, en pas daarna een promotie.",
   "events": [
    {
     "type": "engine",
     "tool": "Claude Code (claude -p)",
     "claude_code_version": "2.1.333",
     "model": "claude-sonnet-5-5",
     "apiKeySource": "none",
     "mcp_servers": [
      {
       "name": "rulebook",
       "status": "connected",
       "source": "dynamic"
      }
     ],
     "builtin_tools": []
    },
    {
     "type": "tool_call",
     "name": "mcp__rulebook__get_latest_briefing",
     "input": {
      "brand": "Ostra Linen"
     }
    },
    {
     "type": "tool_result",
     "content": "{\n  \"status\": \"empty\",\n  \"message\": \"No briefing matches.\"\n}"
    },
    {
     "type": "tool_call",
     "name": "mcp__rulebook__get_latest_briefing",
     "input": {}
    },
    {
     "type": "tool_result",
     "content": "{\n  \"status\": \"ok\",\n  \"run_id\": \"run-001\",\n  \"agent\": \"morning-briefing\",\n  \"brand\": \"ostra-linen\",\n  \"finished_at\": \"2026-12-01T12:57:33Z\",\n  \"briefing\": \"Ostra Linen (fictional brand), 07:30 morning briefing, run-001, 2026-12-01 13:57 Europe/Brussels\\n\\nNumbers (printed from the data file):\\n- MER (revenue / total ad spend): 3.4x (previous 4.3x, target 4x)  <- flagged\\n- Blended CAC: EUR 46 (previous EUR 35, target EUR 38)  <- flagged\\n- Abandoned checkout flow, revenue per recipient: EUR 1.9 (previous EUR 2.7)  <- flagged\\n- Abandoned checkout flow, placed-order rate: 3.1% (previous 4.6%)  <- flagged\\n- Welcome flow, revenue per recipient: EUR 2.4 (previous EUR 2.5)\\n- Post-purchase flow, revenue per recipient: EUR 0.8 (previous EUR 0.8)\\n\\nSummary (agent's words): Efficiency slipped well below target as the sitewide code ended: blended acquisition cost rose sharply and return on ad spend fell short of target. The abandoned checkout flow lost much of its conversion and revenue per recipient, while the welcome and post-purchase flows held steady.\\n\\nRecommendation, promotion (agent's words): Add a modest, time-limited discount code to the abandoned checkout flow only, rather than reopening a sitewide offer, and review its placed-order rate in two days.\\nWhy (agent's words): Last December a similar code in this flow restored its placed-order rate within two days, and doubled searches for discount codes show shoppers are still expecting an offer during the gifting peak. Limiting it to abandoned checkouts protects margin on full-price buyers, and the other flows are stable so the drop looks tied to the code ending.\\n\\nRules given to this run: none\\n\"\n}"
    },
    {
     "type": "tool_call",
     "name": "mcp__rulebook__remember_feedback",
     "input": {
      "run_id": "run-001",
      "output": "recommendation",
      "author": "Frederic",
      "original_note": "stel voor dit merk eerst een test zonder korting voor, en pas daarna een promotie.",
      "rule": "For Ostra Linen, recommend a test without a discount first, and only propose a promotion afterwards."
     }
    },
    {
     "type": "tool_result",
     "content": "{\n  \"status\": \"active\",\n  \"rule_id\": \"rule-7b89a4\",\n  \"path\": \"/ostra-linen/morning-briefing/rule-7b89a4.md\",\n  \"scope\": {\n    \"agent\": \"morning-briefing\",\n    \"brand\": \"ostra-linen\",\n    \"output\": \"recommendation\"\n  },\n  \"message\": \"Saved. The next morning-briefing run for Ostra Linen will be given this rule.\"\n}"
    },
    {
     "type": "assistant_text",
     "text": "Genoteerd, Frederic. De regel is actief (rule-7b89a4).\n\n- **Regel:** voor Ostra Linen stelt de agent eerst een test zonder korting voor en pas daarna een promotie.\n- **Bereik:** de morning-briefing van Ostra Linen, alleen bij de aanbeveling (recommendation).\n- **Aanleiding:** run-001. Die raadde een tijdelijke kortingscode aan in de abandoned checkout flow, dus meteen een promotie.\n\nDe volgende run voor Ostra Linen krijgt de regel mee. De briefing van vanochtend zelf blijft ongewijzigd."
    },
    {
     "type": "final_reply",
     "text": "Genoteerd, Frederic. De regel is actief (rule-7b89a4).\n\n- **Regel:** voor Ostra Linen stelt de agent eerst een test zonder korting voor en pas daarna een promotie.\n- **Bereik:** de morning-briefing van Ostra Linen, alleen bij de aanbeveling (recommendation).\n- **Aanleiding:** run-001. Die raadde een tijdelijke kortingscode aan in de abandoned checkout flow, dus meteen een promotie.\n\nDe volgende run voor Ostra Linen krijgt de regel mee. De briefing van vanochtend zelf blijft ongewijzigd.",
     "is_error": false,
     "num_turns": 4
    }
   ]
  },
  {
   "note": "Frederic here. New house rule for every client: never suggest free shipping until finance approves it.",
   "events": [
    {
     "type": "engine",
     "tool": "Claude Code (claude -p)",
     "claude_code_version": "2.1.333",
     "model": "claude-sonnet-5-5",
     "apiKeySource": "none",
     "mcp_servers": [
      {
       "name": "rulebook",
       "status": "connected",
       "source": "dynamic"
      }
     ],
     "builtin_tools": []
    },
    {
     "type": "tool_call",
     "name": "mcp__rulebook__get_latest_briefing",
     "input": {}
    },
    {
     "type": "tool_result",
     "content": "{\n  \"status\": \"ok\",\n  \"run_id\": \"run-002\",\n  \"agent\": \"morning-briefing\",\n  \"brand\": \"ostra-linen\",\n  \"finished_at\": \"2026-12-01T12:58:36Z\",\n  \"briefing\": \"Ostra Linen (fictional brand), 07:30 morning briefing, run-002, 2026-12-01 13:58 Europe/Brussels\\n\\nNumbers (printed from the data file):\\n- MER (revenue / total ad spend): 3.4x (previous 4.3x, target 4x)  <- flagged\\n- Blended CAC: EUR 46 (previous EUR 35, target EUR 38)  <- flagged\\n- Abandoned checkout flow, revenue per recipient: EUR 1.9 (previous EUR 2.7)  <- flagged\\n- Abandoned checkout flow, placed-order rate: 3.1% (previous 4.6%)  <- flagged\\n- Welcome flow, revenue per recipient: EUR 2.4 (previous EUR 2.5)\\n- Post-purchase flow, revenue per recipient: EUR 0.8 (previous EUR 0.8)\\n\\nSummary (agent's words): Efficiency slipped well below target as the sitewide code ended, with acquisition cost rising sharply and the abandoned checkout flow losing a large share of its conversion and revenue per recipient. Welcome and post-purchase flows held steady.\\n\\nRecommendation, non discount test (agent's words): Launch a non-discount test in the abandoned checkout flow, such as a gift-ready delivery promise, free gift wrapping or a low-stock and delivery-deadline reminder, and run it for a few days before considering any code.\\nWhy (agent's words): The drop looks like a hangover from the ended code and shoppers are now searching for discounts, but the rulebook says to test without a discount first and only propose a promotion afterwards. If the test does not bring the placed-order rate back, a targeted code in that flow can be proposed next, as it worked last year.\\n\\nRules given to this run:\\n- rule-7b89a4 (applied): For Ostra Linen, recommend a test without a discount first, and only propose a promotion afterwards. [saved 2026-12-01 by Frederic]\\n\"\n}"
    },
    {
     "type": "assistant_text",
     "text": "Your rule is for every client, but the rulebook saves each rule against one brand and one agent. The latest briefing is `run-002` (Ostra Linen, morning-briefing), and saving against it would limit the rule to Ostra Linen.\n\nWhich scope do you want?\n1. **Ostra Linen only, for now.** I save it against `run-002`, and you tell me the other brands later.\n2. **Every client.** Give me the list of brands and agents, and I'll save one rule for each.\n\nEither way, I'd save it as a **recommendation** rule: \"Never suggest free shipping until finance approves it.\" Tell me if you'd rather it go under flags or summary."
    },
    {
     "type": "final_reply",
     "text": "Your rule is for every client, but the rulebook saves each rule against one brand and one agent. The latest briefing is `run-002` (Ostra Linen, morning-briefing), and saving against it would limit the rule to Ostra Linen.\n\nWhich scope do you want?\n1. **Ostra Linen only, for now.** I save it against `run-002`, and you tell me the other brands later.\n2. **Every client.** Give me the list of brands and agents, and I'll save one rule for each.\n\nEither way, I'd save it as a **recommendation** rule: \"Never suggest free shipping until finance approves it.\" Tell me if you'd rather it go under flags or summary.",
     "is_error": false,
     "num_turns": 2
    }
   ]
  }
 ],
 "rule_file": {
  "path": "/ostra-linen/morning-briefing/rule-7b89a4.md",
  "content": "# rule-7b89a4\nrule: For Ostra Linen, recommend a test without a discount first, and only propose a promotion afterwards.\nstatus: active\nagent: morning-briefing\nbrand: ostra-linen\noutput: recommendation\ncreated_at: 2026-12-01T12:58:06Z\nauthor_declared: Frederic\nidentified_by: shared key\nsource_run_id: run-001\noriginal_note: stel voor dit merk eerst een test zonder korting voor, en pas daarna een promotie.\n"
 },
 "versions": [
  {
   "at": "2026-12-01T12:58:06Z",
   "operation": "created",
   "path": "/ostra-linen/morning-briefing/rule-7b89a4.md",
   "actor": "Frederic (declared, shared key)",
   "content_sha256": "e07868e022e56ba85eb3207efa3458bcc509635f4d38c05e9d0fcfc17d861637"
  }
 ],
 "inbox_count": 0
};
