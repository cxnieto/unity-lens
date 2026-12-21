import json

import pytest
from mcp import Client

from unity_lens.cli import main
from unity_lens.server import mcp


@pytest.fixture
async def client():
    async with Client(mcp) as c:
        yield c


@pytest.mark.anyio
async def test_tools_listed(client):
    names = {t.name for t in (await client.list_tools()).tools}
    assert names == {"project_info", "list_scripts", "read_script", "find_references", "analyze", "list_rules", "search_docs", "explain_finding"}


@pytest.mark.anyio
async def test_analyze_over_mcp(client, fixture_path):
    res = await client.call_tool("analyze", {"project_path": str(fixture_path), "min_severity": "error"})
    data = res.structured_content
    assert data["counts"] == {"info": 0, "warning": 0, "error": 3}
    assert {f["rule"] for f in data["findings"]} == {"UL001"}


@pytest.mark.anyio
async def test_project_from_env(client, fixture_path, monkeypatch):
    monkeypatch.setenv("UNITY_LENS_PROJECT", str(fixture_path))
    res = await client.call_tool("read_script", {"script": "Assets/Scripts/Pickup.cs"})
    assert "class Pickup" in res.content[0].text


@pytest.mark.anyio
async def test_errors_are_tool_errors(client, fixture_path, monkeypatch):
    monkeypatch.delenv("UNITY_LENS_PROJECT", raising=False)
    assert (await client.call_tool("project_info", {})).is_error
    bad = await client.call_tool("read_script", {"project_path": str(fixture_path), "script": "../../README.md"})
    assert bad.is_error
    missing = await client.call_tool("explain_finding", {"project_path": str(fixture_path), "script": "Assets/Scripts/Pickup.cs", "line": 1, "rule": "UL002"})
    assert missing.is_error


def test_cli_json_and_exit_codes(fixture_path, capsys, tmp_path):
    assert main(["analyze", str(fixture_path), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert len(out["findings"]) == 18
    assert main(["analyze", str(fixture_path), "--fail-on", "error"]) == 1
    assert main(["analyze", str(tmp_path)]) == 2
