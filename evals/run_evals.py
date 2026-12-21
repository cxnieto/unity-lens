"""Score the analyzer against `// expect: ULxxx` labels in the fixture project.

Labels live in comments, which the analyzer blanks out before matching, so they cannot influence detection.
Usage: python evals/run_evals.py [--write]
"""

from __future__ import annotations

import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

from unity_lens.docs import DocIndex
from unity_lens.project import UnityProject
from unity_lens.rules import RULES, analyze_project

ROOT = Path(__file__).parent
FIXTURE = ROOT / "fixtures" / "SampleProject"
LABEL = re.compile(r"//\s*expect:\s*([A-Z0-9, ]+)")


def expected(project: UnityProject) -> set[tuple[str, int, str]]:
    out = set()
    for s in project.scripts:
        for n, line in enumerate(project.read(s).splitlines(), 1):
            if m := LABEL.search(line):
                out |= {(s, n, r.strip()) for r in m.group(1).split(",") if r.strip()}
    return out


def score() -> tuple[str, dict]:
    project = UnityProject(FIXTURE)
    start = time.perf_counter()
    found = {(f.script, f.line, f.rule) for f in analyze_project(project)}
    ms = (time.perf_counter() - start) * 1000
    truth = expected(project)

    per = defaultdict(lambda: [0, 0, 0])
    for key in found | truth:
        per[key[2]][0 if key in found and key in truth else 1 if key in found else 2] += 1

    def pr(tp, fp, fn):
        p = tp / (tp + fp) if tp + fp else 1.0
        r = tp / (tp + fn) if tp + fn else 1.0
        return p, r

    rows = ["| Rule | TP | FP | FN | Precision | Recall |", "|---|---|---|---|---|---|"]
    for rid in RULES:
        tp, fp, fn = per[rid]
        p, r = pr(tp, fp, fn)
        rows.append(f"| {rid} {RULES[rid].name} | {tp} | {fp} | {fn} | {p:.2f} | {r:.2f} |")
    TP, FP, FN = (sum(v[i] for v in per.values()) for i in range(3))
    P, R = pr(TP, FP, FN)
    rows.append(f"| **Total** | **{TP}** | **{FP}** | **{FN}** | **{P:.2f}** | **{R:.2f}** |")

    misses = sorted(truth - found)
    extras = sorted(found - truth)
    lines = [
        f"Fixture: {len(project.scripts)} scripts, {len(truth)} labeled issues. Analysis time: {ms:.1f} ms.",
        "",
        *rows,
        "",
        "Missed (false negatives):",
        *([f"- {s}:{n} {r}" for s, n, r in misses] or ["- none"]),
        "",
        "Unexpected (false positives):",
        *([f"- {s}:{n} {r}" for s, n, r in extras] or ["- none"]),
    ]
    return "\n".join(lines), {"tp": TP, "fp": FP, "fn": FN, "precision": P, "recall": R}


def retrieval() -> tuple[str, dict]:
    cases = json.loads((ROOT / "retrieval.json").read_text(encoding="utf-8"))
    idx = DocIndex.build()
    hit1 = hit3 = 0
    misses = []
    for c in cases:
        rules = [h["source"].removeprefix("kb/")[:5] for h in idx.search(c["query"], 3)]
        hit1 += rules[:1] == [c["expect"]]
        hit3 += c["expect"] in rules
        if rules[:1] != [c["expect"]]:
            misses.append(f'- "{c["query"]}" expected {c["expect"]}, top: {rules[:1] or ["none"]}')
    n = len(cases)
    text = "\n".join(
        [
            f"{n} natural-language questions, each with one correct rule doc.",
            "",
            "| Metric | Value |",
            "|---|---|",
            f"| Hit@1 | {hit1}/{n} ({hit1 / n:.2f}) |",
            f"| Hit@3 | {hit3}/{n} ({hit3 / n:.2f}) |",
            "",
            "Top-1 misses:",
            *(misses or ["- none"]),
        ]
    )
    return text, {"hit1": hit1 / n, "hit3": hit3 / n}


if __name__ == "__main__":
    report, _ = score()
    docs, _ = retrieval()
    full = f"## Static rules\n\n{report}\n\n## Doc retrieval (BM25)\n\n{docs}\n"
    print(full)
    if "--write" in sys.argv:
        (ROOT / "results.md").write_text("# Eval results\n\n" + full, encoding="utf-8")
