"""Keeps the parts of a `claude -p --output-format stream-json` transcript that show the loop:
the engine (model, apiKeySource, MCP server), each tool call, each tool result, the final reply.
Drops paths, session ids and local configuration."""
import json
import sys

src, dst = sys.argv[1], sys.argv[2]
out = []
for line in open(src, encoding="utf-8"):
    e = json.loads(line)
    t = e.get("type")
    if t == "system" and e.get("subtype") == "init":
        out.append({"type": "engine", "tool": "Claude Code (claude -p)", "claude_code_version": e.get("claude_code_version"),
                    "model": e.get("model"), "apiKeySource": e.get("apiKeySource"),
                    "mcp_servers": e.get("mcp_servers"), "builtin_tools": [x for x in e.get("tools", []) if not x.startswith("mcp__")]})
    elif t == "assistant":
        for c in e["message"]["content"]:
            if c["type"] == "tool_use":
                out.append({"type": "tool_call", "name": c["name"], "input": c["input"]})
            elif c["type"] == "text" and c["text"].strip():
                out.append({"type": "assistant_text", "text": c["text"]})
    elif t == "user":
        content = e["message"]["content"]
        if isinstance(content, list):
            for c in content:
                if c.get("type") == "tool_result":
                    body = c.get("content")
                    if isinstance(body, list):
                        body = "".join(x.get("text", "") for x in body)
                    out.append({"type": "tool_result", "content": body})
    elif t == "result":
        out.append({"type": "final_reply", "text": e.get("result"), "is_error": e.get("is_error"), "num_turns": e.get("num_turns")})
json.dump(out, open(dst, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(f"{len(out)} events -> {dst}")
