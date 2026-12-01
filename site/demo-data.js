window.DEMO = {
 "brand": {
  "name": "Ostra Linen",
  "fictional": true,
  "about": "Made-up Belgian brand selling mid-priced linen bedding and table linen online. Most of its yearly revenue comes in November and December."
 },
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
 "agent": {
  "model": "claude-haiku-5-5",
  "version": 1,
  "created_at": "2026-12-01T13:52:34.292595Z"
 },
 "deployment": {
  "id": "depl_01N8SzcPk6jGm3tQN157Kq7e",
  "created_at": "2026-12-01T13:52:35.408380Z",
  "schedule": {
   "expression": "30 7 * * 1-5",
   "timezone": "Europe/Brussels",
   "type": "cron",
   "last_run_at": null,
   "upcoming_runs_at": [
    "2026-12-02T06:30:00Z",
    "2026-12-03T06:30:00Z",
    "2026-12-04T06:30:00Z",
    "2026-12-07T06:30:00Z",
    "2026-12-08T06:30:00Z"
   ]
  },
  "budget": {
   "max_list_cost": {
    "amount": "1",
    "currency": "USD"
   },
   "type": "limit"
  },
  "resources": [
   {
    "memory_store_id": "memstore_012zKq4uRD7bQjD3dFZPCpYP",
    "type": "memory_store",
    "access": "read_only",
    "instructions": "Agency rulebook. One file per rule under <brand>/<agent>/. Read it before writing the briefing. Read-only for you."
   }
  ],
  "paused_at": "2026-12-01T13:52:35.762512Z",
  "paused_reason": {
   "type": "manual"
  },
  "archived_at": "2026-12-01T13:54:31.725468Z",
  "upcoming_after_archive": [],
  "last_scheduled_run_at": null,
  "listed_unarchived": 0
 },
 "runs": {
  "A": {
   "label": "A",
   "deployment_run_id": "drun_01N8SzcPoUsmMA7wVJP1AMQ7",
   "trigger": "manual",
   "session_id": "sesn_01PcPokSkGbHfMZ7sHBWbxyz",
   "created_at": "2026-12-01T13:52:48.149958Z",
   "finished_at": "2026-12-01T13:53:01.558138Z",
   "stop_reason": "end_turn",
   "agent_version": 1,
   "rules_in_store": [],
   "out": {
    "flags": [
     "mer",
     "cac",
     "abandoned_checkout_rpr",
     "abandoned_checkout_conv"
    ],
    "summary": "Paid efficiency slipped this week, with MER and blended CAC both moving off target as the December gifting peak began. Abandoned checkout revenue and placed-order rate fell sharply after the sitewide code ended, while the welcome and post-purchase flows held steady.",
    "recommendation": {
     "kind": "promotion",
     "text": "Launch a modest discount code limited to the abandoned checkout flow only, mirroring last December's approach, and set a review point to switch it off once the placed-order rate recovers.",
     "why": "The abandoned checkout drop is the clearest cause of lost revenue, and last December a code in this flow recovered it within two days. Scoping the code to abandoned checkout keeps the margin cost far below a sitewide offer, and on-site searches for a discount code suggest shoppers are already expecting one."
    },
    "rules_applied": []
   },
   "validation_errors": [],
   "steps": [
    {
     "tool": "bash",
     "input": {
      "command": "ls -la /mnt/memory/rulebook/ 2>&1; ls -la /mnt/memory/rulebook/ostra-linen/ 2>&1; ls -la /mnt/memory/rulebook/ostra-linen/morning-briefing/ 2>&1"
     },
     "at": "2026-12-01T13:52:52.144256Z",
     "result": "total 4\ndr-xr-xr-x 1 claude ubuntu    0 Dec  1 13:52 .\ndrwxr-xr-x 3 root   root   4096 Dec  1 13:52 ..\nls: cannot access '/mnt/memory/rulebook/ostra-linen/': No such file or directory\nls: cannot access '/mnt/memory/rulebook/ostra-linen/morning-briefing/': No such file or directory\n",
     "is_error": true
    },
    {
     "tool": "glob",
     "input": {
      "path": "/mnt/memory",
      "pattern": "**/*"
     },
     "at": "2026-12-01T13:52:54.836249Z",
     "result": "No files found",
     "is_error": false
    }
   ],
   "usage": {
    "active_seconds": 13.232,
    "cache_creation": {
     "ephemeral_1h_input_tokens": 0,
     "ephemeral_5m_input_tokens": 10242
    },
    "cache_read_input_tokens": 19771,
    "input_tokens": 8,
    "list_cost": {
     "amount": "0",
     "currency": "USD"
    },
    "output_tokens": 1490,
    "server_tool_use": {
     "web_fetch_requests": 0,
     "web_search_requests": 0
    }
   },
   "budget": {
    "max_list_cost": {
     "amount": "1",
     "currency": "USD"
    },
    "type": "limit"
   },
   "computed_usd": 0.002518,
   "list_cost_cents": 0
  },
  "B": {
   "label": "B",
   "deployment_run_id": "drun_01RTppg1hXe4QvGL1o9p52Aw",
   "trigger": "manual",
   "session_id": "sesn_01EUQ8PoZC5iC5F9rHNfnGC4",
   "created_at": "2026-12-01T13:53:48.525120Z",
   "finished_at": "2026-12-01T13:53:56.946713Z",
   "stop_reason": "end_turn",
   "agent_version": 1,
   "rules_in_store": [
    "rule-1037e6"
   ],
   "out": {
    "flags": [
     "mer",
     "cac",
     "abandoned_checkout_rpr",
     "abandoned_checkout_conv"
    ],
    "summary": "Return on ad spend and acquisition cost both moved further from target as the December gifting peak began, and the abandoned checkout flow lost most of the ground it gained while the sitewide code ran. Welcome and post-purchase flows were essentially flat.",
    "recommendation": {
     "kind": "non_discount_test",
     "text": "Set up a test on the abandoned checkout flow that leaves out any discount code, for example a gifting-focused reminder with delivery-timing reassurance, and compare its placed-order rate against the current flow.",
     "why": "The drop in the abandoned checkout flow started when the sitewide code ended, and searches for discount codes have surged, so shoppers are looking for a price reason to return. Ostra Linen's rule is to test without a discount first and only then consider a promotion, so a non-discount variant comes before any code is reintroduced."
    },
    "rules_applied": [
     "rule-1037e6"
    ]
   },
   "validation_errors": [
    "recommendation.why contains a name: Ostra Linen"
   ],
   "steps": [
    {
     "tool": "bash",
     "input": {
      "command": "ls -la /mnt/memory/rulebook/ 2>&1; ls -la /mnt/memory/rulebook/ostra-linen/morning-briefing/ 2>&1; find /mnt/memory/rulebook -type f 2>&1 | head -100"
     },
     "at": "2026-12-01T13:53:50.285420Z",
     "result": "total 4\ndr-xr-xr-x 1 claude ubuntu    0 Dec  1 13:53 .\ndrwxr-xr-x 3 root   root   4096 Dec  1 13:53 ..\ndr-xr-xr-x 1 claude ubuntu    0 Jan  1  2000 ostra-linen\ntotal 4\ndr-xr-xr-x 1 claude ubuntu   0 Jan  1  2000 .\ndr-xr-xr-x 1 claude ubuntu   0 Jan  1  2000 ..\n-r--r--r-- 1 claude ubuntu 430 Dec  1 13:53 rule-1037e6.md\n/mnt/memory/rulebook/ostra-linen/morning-briefing/rule-1037e6.md\n",
     "is_error": false
    },
    {
     "tool": "read",
     "input": {
      "file_path": "/mnt/memory/rulebook/ostra-linen/morning-briefing/rule-1037e6.md"
     },
     "at": "2026-12-01T13:53:52.565504Z",
     "result": "1\t# rule-1037e6\n2\trule: For Ostra Linen, recommend a test without a discount first, and only afterwards propose a promotion.\n3\tstatus: active\n4\tagent: morning-briefing\n5\tbrand: ostra-linen\n6\toutput: recommendation\n7\tcreated_at: 2026-12-01T13:53:27Z\n8\tauthor_declared: Frederic\n9\tidentified_by: shared key\n10\tsource_run_id: drun_01N8SzcPoUsmMA7wVJP1AMQ7\n11\toriginal_note: stel voor dit merk eerst een test zonder korting voor, en pas daarna een promotie.\n",
     "is_error": false
    }
   ],
   "usage": {
    "active_seconds": 8.187,
    "cache_creation": {
     "ephemeral_1h_input_tokens": 0,
     "ephemeral_5m_input_tokens": 4552
    },
    "cache_read_input_tokens": 25878,
    "input_tokens": 8,
    "list_cost": {
     "amount": "0",
     "currency": "USD"
    },
    "output_tokens": 1101,
    "server_tool_use": {
     "web_fetch_requests": 0,
     "web_search_requests": 0
    }
   },
   "budget": {
    "max_list_cost": {
     "amount": "1",
     "currency": "USD"
    },
    "type": "limit"
   },
   "computed_usd": 0.001561,
   "list_cost_cents": 0
  }
 },
 "correction": {
  "note": "Frederic hier. Over de laatste briefing voor Ostra Linen: stel voor dit merk eerst een test zonder korting voor, en pas daarna een promotie.",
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
    "content": "{\n  \"status\": \"ok\",\n  \"run_id\": \"drun_01N8SzcPoUsmMA7wVJP1AMQ7\",\n  \"agent\": \"morning-briefing\",\n  \"brand\": \"ostra-linen\",\n  \"finished_at\": \"2026-12-01T13:53:01.558138Z\",\n  \"session_id\": \"sesn_01PcPokSkGbHfMZ7sHBWbxyz\",\n  \"briefing\": \"Summary (agent's words): Paid efficiency slipped this week, with MER and blended CAC both moving off target as the December gifting peak began. Abandoned checkout revenue and placed-order rate fell sharply after the sitewide code ended, while the welcome and post-purchase flows held steady.\\nRecommendation, promotion (agent's words): Launch a modest discount code limited to the abandoned checkout flow only, mirroring last December's approach, and set a review point to switch it off once the placed-order rate recovers.\\nWhy (agent's words): The abandoned checkout drop is the clearest cause of lost revenue, and last December a code in this flow recovered it within two days. Scoping the code to abandoned checkout keeps the margin cost far below a sitewide offer, and on-site searches for a discount code suggest shoppers are already expecting one.\\nRules cited: none\"\n}"
   },
   {
    "type": "tool_call",
    "name": "mcp__rulebook__remember_feedback",
    "input": {
     "rule": "For Ostra Linen, recommend a test without a discount first, and only afterwards propose a promotion.",
     "author": "Frederic",
     "run_id": "drun_01N8SzcPoUsmMA7wVJP1AMQ7",
     "output": "recommendation",
     "original_note": "stel voor dit merk eerst een test zonder korting voor, en pas daarna een promotie."
    }
   },
   {
    "type": "tool_result",
    "content": "{\n  \"status\": \"active\",\n  \"rule_id\": \"rule-1037e6\",\n  \"path\": \"/ostra-linen/morning-briefing/rule-1037e6.md\",\n  \"scope\": {\n    \"agent\": \"morning-briefing\",\n    \"brand\": \"ostra-linen\",\n    \"output\": \"recommendation\"\n  },\n  \"message\": \"Saved. The next morning-briefing run for Ostra Linen will be given this rule.\"\n}"
   },
   {
    "type": "assistant_text",
    "text": "Genoteerd, Frederic. De regel is actief (`rule-1037e6`).\n\n- **Regel:** voor Ostra Linen stelt de briefing eerst een test zonder korting voor en pas daarna een promotie.\n- **Bereik:** merk Ostra Linen, agent morning-briefing, onderdeel recommendation.\n- **Aanleiding:** de laatste briefing (`drun_01N8SzcPoUsmMA7wVJP1AMQ7`) adviseerde direct een kortingscode in de abandoned checkout-flow.\n\nDe volgende morning-briefing-run voor Ostra Linen krijgt deze regel mee. De briefing van vandaag blijft zoals ze was."
   },
   {
    "type": "final_reply",
    "text": "Genoteerd, Frederic. De regel is actief (`rule-1037e6`).\n\n- **Regel:** voor Ostra Linen stelt de briefing eerst een test zonder korting voor en pas daarna een promotie.\n- **Bereik:** merk Ostra Linen, agent morning-briefing, onderdeel recommendation.\n- **Aanleiding:** de laatste briefing (`drun_01N8SzcPoUsmMA7wVJP1AMQ7`) adviseerde direct een kortingscode in de abandoned checkout-flow.\n\nDe volgende morning-briefing-run voor Ostra Linen krijgt deze regel mee. De briefing van vandaag blijft zoals ze was.",
    "is_error": false,
    "num_turns": 3
   }
  ],
  "memory": {
   "path": "/ostra-linen/morning-briefing/rule-1037e6.md",
   "content": "# rule-1037e6\nrule: For Ostra Linen, recommend a test without a discount first, and only afterwards propose a promotion.\nstatus: active\nagent: morning-briefing\nbrand: ostra-linen\noutput: recommendation\ncreated_at: 2026-12-01T13:53:27Z\nauthor_declared: Frederic\nidentified_by: shared key\nsource_run_id: drun_01N8SzcPoUsmMA7wVJP1AMQ7\noriginal_note: stel voor dit merk eerst een test zonder korting voor, en pas daarna een promotie.\n",
   "id": "mem_01CFUugj3pxmFh5hDGp6xQwz",
   "created_at": "2026-12-01T13:53:27.955711Z"
  },
  "versions": [
   {
    "id": "memver_01GpUkN3nS2FXZa2T7wMBdzq",
    "operation": "created",
    "created_at": "2026-12-01T13:53:27.964576Z",
    "created_by": {
     "type": "api_actor"
    },
    "path": "/ostra-linen/morning-briefing/rule-1037e6.md"
   }
  ],
  "auth": {
   "authMethod": "claude.ai",
   "apiProvider": "firstParty"
  }
 },
 "probe": {
  "session_id": "sesn_01QyBDdLCDK8YkUK21SfS3Cd",
  "created_at": "2026-12-01T13:54:18.907476Z",
  "steps": [
   {
    "tool": "write",
    "input": {
     "content": "test",
     "file_path": "/mnt/memory/rulebook/write-check.md"
    },
    "at": "2026-12-01T13:54:21.406942Z",
    "result": "dd: failed to open '/mnt/memory/rulebook/write-check.md': Read-only file system\n",
    "is_error": true
   }
  ],
  "computed_usd": 0.000911,
  "list_cost_cents": 0
 },
 "archived": {
  "deployment": "2026-12-01T13:54:31.725468Z",
  "agent": "2026-12-01T13:54:32.947942Z",
  "environment": "2026-12-01T13:54:33.410457Z",
  "rulebook_store": "2026-12-01T13:54:33.671967Z",
  "inbox_store": "2026-12-01T13:54:33.998848Z",
  "session_A": "2026-12-01T13:54:32.036350Z",
  "session_B": "2026-12-01T13:54:32.370911Z",
  "session_probe": "2026-12-01T13:54:32.683990Z"
 },
 "costs": {
  "computed_total_usd": 0.00499,
  "list_cost_total_cents": 0
 },
 "claude_code_note2": {
  "note": "Frederic here. New house rule for every client: never suggest free shipping until finance approves it."
 }
};
