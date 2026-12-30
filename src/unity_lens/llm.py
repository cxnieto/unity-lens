"""Optional explanations from a local model served by Ollama."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

from .docs import rule_doc
from .rules import Finding

SYSTEM = (
    "You are a senior Unity engineer reviewing one finding from a static analyzer. "
    "Use only the rule documentation and the code provided. Be concise: explain why this line is a problem "
    "in this specific script, then give the corrected C# for the affected lines. If the finding is a false "
    "positive in this context, say so plainly and explain why."
)


def _context(source: str, line: int, radius: int = 12) -> str:
    lines = source.splitlines()
    lo, hi = max(0, line - 1 - radius), min(len(lines), line + radius)
    return "\n".join(f"{n:>4}{'>' if n == line else ' '} {lines[n - 1]}" for n in range(lo + 1, hi + 1))


def build_messages(finding: Finding, source: str) -> list[dict]:
    user = (
        f"Rule {finding.rule} ({finding.name}), severity {finding.severity}, at {finding.script}:{finding.line}.\n"
        f"Analyzer message: {finding.message}\n\n"
        f"Rule documentation:\n{rule_doc(finding.rule)}\n\n"
        f"Code (the flagged line is marked with >):\n```csharp\n{_context(source, finding.line)}\n```"
    )
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def explain(finding: Finding, source: str, model: str | None = None, host: str | None = None, timeout: float = 120) -> dict:
    model = model or os.environ.get("UNITY_LENS_MODEL", "qwen2.5")
    host = (host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")).rstrip("/")
    if not host.startswith("http"):
        host = f"http://{host}"
    body = json.dumps({"model": model, "messages": build_messages(finding, source), "stream": False, "options": {"temperature": 0}})
    req = urllib.request.Request(f"{host}/api/chat", body.encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            content = re.sub(r"<think>.*?</think>", "", json.load(resp)["message"]["content"], flags=re.S).strip()
        return {"model": model, "explanation": content, "finding": finding.to_dict()}
    except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as e:
        return {
            "model": None,
            "error": f"Ollama not reachable at {host} ({e}). Showing the rule documentation instead.",
            "explanation": rule_doc(finding.rule),
            "finding": finding.to_dict(),
        }
