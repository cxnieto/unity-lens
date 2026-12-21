"""Read-only access to a Unity project on disk."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

INPUT_HANDLERS = {0: "legacy", 1: "new", 2: "both"}
_CLASS_RE = re.compile(r"\b(?:class|struct|interface|enum)\s+([A-Za-z_]\w*)")


class ProjectError(ValueError):
    pass


@dataclass(frozen=True)
class Reference:
    script: str
    line: int
    text: str


class UnityProject:
    def __init__(self, path: str | Path) -> None:
        root = Path(path).expanduser().resolve()
        for candidate in (root, *root.parents):
            if (candidate / "Assets").is_dir() and (candidate / "ProjectSettings").is_dir():
                self.root = candidate
                return
        raise ProjectError(f"No Unity project (Assets/ + ProjectSettings/) found at or above {root}")

    @cached_property
    def unity_version(self) -> str | None:
        f = self.root / "ProjectSettings" / "ProjectVersion.txt"
        if f.is_file():
            m = re.search(r"m_EditorVersion:\s*(\S+)", f.read_text(encoding="utf-8", errors="replace"))
            return m.group(1) if m else None
        return None

    @cached_property
    def input_handler(self) -> str:
        f = self.root / "ProjectSettings" / "ProjectSettings.asset"
        if f.is_file():
            m = re.search(r"activeInputHandler:\s*(\d)", f.read_text(encoding="utf-8", errors="replace"))
            if m:
                return INPUT_HANDLERS.get(int(m.group(1)), "unknown")
        return "legacy" if "com.unity.inputsystem" not in self.packages else "unknown"

    @cached_property
    def packages(self) -> dict[str, str]:
        f = self.root / "Packages" / "manifest.json"
        if not f.is_file():
            return {}
        try:
            return dict(json.loads(f.read_text(encoding="utf-8")).get("dependencies", {}))
        except json.JSONDecodeError:
            return {}

    @cached_property
    def render_pipeline(self) -> str:
        if "com.unity.render-pipelines.universal" in self.packages:
            return "URP"
        if "com.unity.render-pipelines.high-definition" in self.packages:
            return "HDRP"
        return "Built-in"

    @cached_property
    def scripts(self) -> list[str]:
        assets = self.root / "Assets"
        return sorted(p.relative_to(self.root).as_posix() for p in assets.rglob("*.cs") if p.is_file())

    def resolve(self, script: str) -> Path:
        p = (self.root / script).resolve()
        if not p.is_relative_to(self.root) or p.suffix != ".cs" or not p.is_file():
            raise ProjectError(f"Not a C# script inside the project: {script}")
        return p

    def read(self, script: str) -> str:
        return self.resolve(script).read_text(encoding="utf-8-sig", errors="replace")

    def info(self) -> dict:
        return {
            "root": str(self.root),
            "unity_version": self.unity_version,
            "render_pipeline": self.render_pipeline,
            "input_handler": self.input_handler,
            "script_count": len(self.scripts),
            "packages": self.packages,
        }

    def script_summaries(self) -> list[dict]:
        out = []
        for s in self.scripts:
            text = self.read(s)
            out.append({"script": s, "lines": text.count("\n") + 1, "types": _CLASS_RE.findall(text)})
        return out

    def find_references(self, symbol: str, limit: int = 200) -> list[Reference]:
        if not re.fullmatch(r"[A-Za-z_][\w.]*", symbol):
            raise ProjectError("Symbol must be a C# identifier, optionally dotted")
        pattern = re.compile(rf"(?<!\w){re.escape(symbol)}\b")
        refs = []
        for s in self.scripts:
            for n, line in enumerate(self.read(s).splitlines(), 1):
                if pattern.search(line):
                    refs.append(Reference(s, n, line.strip()))
                    if len(refs) >= limit:
                        return refs
        return refs
