"""BM25 retrieval over the built-in rule docs plus any local folder of Markdown/text docs."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

KB_DIR = Path(__file__).parent / "kb"
_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = frozenset("a an and are as at be but by for from has in is it its of on or that the this to was with you your".split())


def tokenize(text: str) -> list[str]:
    words = []
    for raw in re.findall(r"[A-Za-z0-9_]+", text):
        parts = [w.lower() for w in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", raw)]
        words += parts if len(parts) > 1 else []
        words.append(raw.lower())
    return [w for w in words if _TOKEN.fullmatch(w) and w not in _STOP]


@dataclass(frozen=True)
class Chunk:
    source: str
    heading: str
    text: str


def _chunks(path: Path, label: str) -> list[Chunk]:
    text = path.read_text(encoding="utf-8", errors="replace")
    sections = re.split(r"(?m)^(?=#{1,3} )", text)
    out = []
    title = ""
    for sec in sections:
        if not sec.strip():
            continue
        head = sec.splitlines()[0].lstrip("# ").strip() if sec.startswith("#") else path.stem
        title = title or head
        out.append(Chunk(label, head if head == title else f"{title} > {head}", sec.strip()))
    return out


class DocIndex:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75) -> None:
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.tf = [Counter(tokenize(c.heading + " " + c.text)) for c in chunks]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = sum(self.len) / len(self.len) if self.len else 0.0
        df = Counter(w for t in self.tf for w in t)
        n = len(chunks)
        self.idf = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w, d in df.items()}

    @classmethod
    def build(cls, extra_dir: str | Path | None = None) -> DocIndex:
        chunks = [c for p in sorted(KB_DIR.glob("*.md")) for c in _chunks(p, f"kb/{p.name}")]
        if extra_dir:
            root = Path(extra_dir).expanduser()
            for p in sorted(root.rglob("*")):
                if p.suffix.lower() in (".md", ".txt") and p.is_file():
                    chunks += _chunks(p, p.relative_to(root).as_posix())
        return cls(chunks)

    def search(self, query: str, k: int = 3) -> list[dict]:
        q = set(tokenize(query))
        scored = []
        for i, tf in enumerate(self.tf):
            s = 0.0
            for w in q & tf.keys():
                f = tf[w]
                s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            if s > 0:
                scored.append((s, i))
        scored.sort(reverse=True)
        return [{"source": self.chunks[i].source, "section": self.chunks[i].heading, "score": round(s, 3), "text": self.chunks[i].text} for s, i in scored[:k]]


@lru_cache(maxsize=4)
def get_index(extra_dir: str | None = None) -> DocIndex:
    return DocIndex.build(extra_dir)


def rule_doc(rule_id: str) -> str:
    match = next(KB_DIR.glob(f"{rule_id}-*.md"), None)
    return match.read_text(encoding="utf-8") if match else ""
