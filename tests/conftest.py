from pathlib import Path

import pytest

FIXTURE = Path(__file__).parents[1] / "evals" / "fixtures" / "SampleProject"


@pytest.fixture
def fixture_path() -> Path:
    return FIXTURE


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def make_project(tmp_path):
    def build(scripts: dict[str, str], handler: int | None = 1) -> Path:
        (tmp_path / "ProjectSettings").mkdir(exist_ok=True)
        if handler is not None:
            (tmp_path / "ProjectSettings" / "ProjectSettings.asset").write_text(f"PlayerSettings:\n  activeInputHandler: {handler}\n")
        for name, src in scripts.items():
            p = tmp_path / "Assets" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src)
        return tmp_path

    return build
