"""Command line: unity-lens analyze | rules | docs | serve."""

from __future__ import annotations

import argparse
import json
import sys

from .docs import get_index
from .project import ProjectError, UnityProject
from .rules import RULES, SEVERITIES, analyze_project


def _analyze(args: argparse.Namespace) -> int:
    project = UnityProject(args.path)
    findings = analyze_project(project, args.min_severity)
    if args.json:
        print(json.dumps({"project": project.info(), "findings": [f.to_dict() for f in findings]}, indent=2))
    else:
        info = project.info()
        print(f"{info['root']}  Unity {info['unity_version']}  {info['render_pipeline']}  input={info['input_handler']}  scripts={info['script_count']}")
        for f in findings:
            print(f"{f.script}:{f.line}: {f.severity} {f.rule} {f.name}: {f.message}\n    {f.code}")
        counts = {s: sum(f.severity == s for f in findings) for s in SEVERITIES}
        print(f"\n{len(findings)} findings  " + "  ".join(f"{k}={v}" for k, v in counts.items()))
    fail = SEVERITIES.index(args.fail_on) if args.fail_on else None
    return 1 if fail is not None and any(SEVERITIES.index(f.severity) >= fail for f in findings) else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="unity-lens", description="Static review and MCP server for Unity projects.")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="Run the rules on a project and print findings")
    a.add_argument("path", nargs="?", default=".")
    a.add_argument("--json", action="store_true")
    a.add_argument("--min-severity", choices=SEVERITIES, default="info")
    a.add_argument("--fail-on", choices=SEVERITIES, help="Exit 1 if any finding is at or above this severity")

    sub.add_parser("rules", help="List rules")

    d = sub.add_parser("docs", help="Search the knowledge base")
    d.add_argument("query")
    d.add_argument("-k", type=int, default=3)
    d.add_argument("--extra", help="Extra folder of .md/.txt docs to index")

    sub.add_parser("serve", help="Start the MCP server on stdio")

    args = p.parse_args(argv)
    try:
        if args.cmd == "analyze":
            return _analyze(args)
        if args.cmd == "rules":
            for r in RULES.values():
                print(f"{r.id}  {r.severity:<7}  {r.name:<22}  {r.summary}")
        elif args.cmd == "docs":
            for hit in get_index(args.extra).search(args.query, args.k):
                print(f"[{hit['score']}] {hit['source']} :: {hit['section']}")
        elif args.cmd == "serve":
            from .server import main as serve

            serve()
    except ProjectError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
