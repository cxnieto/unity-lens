import pytest

from unity_lens.project import ProjectError, UnityProject


def test_info_from_fixture(fixture_path):
    info = UnityProject(fixture_path / "Assets" / "Scripts").info()
    assert info["root"] == str(fixture_path.resolve())
    assert info["unity_version"] == "6000.3.15f1"
    assert info["render_pipeline"] == "URP"
    assert info["input_handler"] == "new"
    assert info["script_count"] == 5


def test_not_a_project(tmp_path):
    with pytest.raises(ProjectError):
        UnityProject(tmp_path)


def test_read_rejects_paths_outside_project(fixture_path, tmp_path):
    p = UnityProject(fixture_path)
    for bad in ("../../../pyproject.toml", "ProjectSettings/ProjectVersion.txt", "Assets/Scripts/Missing.cs", str(tmp_path / "x.cs")):
        with pytest.raises(ProjectError):
            p.read(bad)


def test_script_summaries(fixture_path):
    rows = {r["script"]: r for r in UnityProject(fixture_path).script_summaries()}
    assert rows["Assets/Scripts/Pickup.cs"]["types"] == ["Pickup"]


def test_find_references(fixture_path):
    refs = UnityProject(fixture_path).find_references("PlayerController")
    assert {r.script for r in refs} == {"Assets/Scripts/PlayerController.cs", "Assets/Scripts/EnemySpawner.cs"}
    assert any("player.transform" in r.text for r in UnityProject(fixture_path).find_references("transform"))
    with pytest.raises(ProjectError):
        UnityProject(fixture_path).find_references("bad symbol;")


@pytest.mark.parametrize("handler,expected", [(None, "legacy"), (0, "legacy"), (2, "both"), (7, "unknown")])
def test_input_handler(make_project, handler, expected):
    assert UnityProject(make_project({"A.cs": ""}, handler=handler)).input_handler == expected
