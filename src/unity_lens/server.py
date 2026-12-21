"""MCP server exposing a Unity project to an LLM client over stdio."""

from __future__ import annotations

import os
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from . import llm
from .docs import get_index
from .project import ProjectError, UnityProject
from .rules import RULES, SEVERITIES, analyze_project, analyze_source

mcp = MCPServer(
    "unity-lens",
    instructions=(
        "Tools for reading and reviewing a Unity project. Call project_info first. "
        "Paths to scripts are relative to the project root, e.g. Assets/Scripts/Player.cs. "
        "If project_path is omitted, UNITY_LENS_PROJECT is used."
    ),
)


def _project(project_path: str | None) -> UnityProject:
    path = project_path or os.environ.get("UNITY_LENS_PROJECT")
    if not path:
        raise ToolError("Pass project_path or set UNITY_LENS_PROJECT.")
    try:
        return UnityProject(path)
    except ProjectError as e:
        raise ToolError(str(e)) from e


def _guard(fn, *args):
    try:
        return fn(*args)
    except ProjectError as e:
        raise ToolError(str(e)) from e


@mcp.tool()
def project_info(project_path: str | None = None) -> dict[str, Any]:
    """Unity version, render pipeline, active input handling, package list and script count."""
    return _project(project_path).info()


@mcp.tool()
def list_scripts(project_path: str | None = None) -> list[dict[str, Any]]:
    """Every C# script under Assets/ with its line count and declared types."""
    return _project(project_path).script_summaries()


@mcp.tool()
def read_script(script: str, project_path: str | None = None) -> str:
    """Full source of one script, path relative to the project root."""
    return _guard(_project(project_path).read, script)


@mcp.tool()
def find_references(symbol: str, project_path: str | None = None) -> list[dict[str, Any]]:
    """Every line in the project's scripts that mentions a C# identifier (e.g. PlayerHealth or TakeDamage)."""
    return [r.__dict__ for r in _guard(_project(project_path).find_references, symbol)]


@mcp.tool()
def analyze(project_path: str | None = None, script: str | None = None, min_severity: str = "info") -> dict[str, Any]:
    """Run the static rules on the whole project, or on one script. min_severity: info, warning or error."""
    if min_severity not in SEVERITIES:
        raise ToolError(f"min_severity must be one of {SEVERITIES}")
    project = _project(project_path)
    if script:
        _guard(project.resolve, script)
    findings = analyze_project(project, min_severity, [script] if script else None)
    counts = {s: sum(f.severity == s for f in findings) for s in SEVERITIES}
    return {"input_handler": project.input_handler, "counts": counts, "findings": [f.to_dict() for f in findings]}


@mcp.tool()
def list_rules() -> list[dict[str, Any]]:
    """The rules the analyzer applies, with severity and fix."""
    return [r.__dict__ for r in RULES.values()]


@mcp.tool()
def search_docs(query: str, k: int = 3) -> list[dict[str, Any]]:
    """Search the rule knowledge base (and UNITY_LENS_DOCS, if set) and return matching sections with their source."""
    return get_index(os.environ.get("UNITY_LENS_DOCS")).search(query, max(1, min(k, 10)))


@mcp.tool()
def explain_finding(script: str, line: int, rule: str, project_path: str | None = None) -> dict[str, Any]:
    """Explain one finding with the local Ollama model, grounded in the rule doc and surrounding code."""
    project = _project(project_path)
    source = _guard(project.read, script)
    match = [f for f in analyze_source(script, source, project.input_handler, {rule}) if f.line == line]
    if not match:
        raise ToolError(f"No {rule} finding at {script}:{line}. Run analyze first.")
    return llm.explain(match[0], source)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
