"""Lightweight C# source helpers: blank out comments and literals, locate method bodies."""

from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass


def sanitize(src: str) -> str:
    """Replace comment and string/char literal contents with spaces, keeping offsets and newlines.

    String delimiters and the `$` / `@` prefixes are kept so rules can still see that a literal exists.
    """
    out = list(src)
    i, n = 0, len(src)

    def blank(a: int, b: int) -> None:
        for k in range(a, b):
            if out[k] != "\n":
                out[k] = " "

    while i < n:
        c = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "/":
            end = src.find("\n", i)
            end = n if end == -1 else end
            blank(i, end)
            i = end
        elif c == "/" and nxt == "*":
            end = src.find("*/", i + 2)
            end = n if end == -1 else end + 2
            blank(i, end)
            i = end
        elif c == '"' or (c in "$@" and nxt == '"') or (c in "$@" and nxt in "$@" and src[i + 2 : i + 3] == '"'):
            prefix = 0
            while src[i + prefix] in "$@":
                prefix += 1
            verbatim = "@" in src[i : i + prefix]
            start = i + prefix + 1
            j = start
            while j < n:
                if verbatim and src[j] == '"' and src[j + 1 : j + 2] == '"':
                    j += 2
                elif not verbatim and src[j] == "\\":
                    j += 2
                elif src[j] == '"' or (not verbatim and src[j] == "\n"):
                    break
                else:
                    j += 1
            blank(start, min(j, n))
            i = j + 1
        elif c == "'":
            j = i + 1
            while j < n and src[j] != "'" and src[j] != "\n":
                j += 2 if src[j] == "\\" else 1
            blank(i + 1, min(j, n))
            i = j + 1
        else:
            i += 1
    return "".join(out)


class LineIndex:
    def __init__(self, text: str) -> None:
        self._starts = [0] + [m.end() for m in re.finditer("\n", text)]

    def line_of(self, offset: int) -> int:
        return bisect_right(self._starts, offset)


@dataclass(frozen=True)
class Method:
    name: str
    start: int
    body_start: int
    body_end: int

    def body(self, text: str) -> str:
        return text[self.body_start : self.body_end]


def _match_brace(text: str, open_idx: int) -> int:
    depth = 0
    for k in range(open_idx, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return k
    return len(text)


_METHOD_RE = re.compile(r"\b(?:void|IEnumerator)\s+(?P<name>[A-Za-z_]\w*)\s*\([^;{)]*\)\s*(?:where\s+[^{]+)?\{")


_EXPR_METHOD_RE = re.compile(r"\b(?:void|IEnumerator)\s+(?P<name>[A-Za-z_]\w*)\s*\([^;{)]*\)\s*=>")


def find_methods(clean: str) -> list[Method]:
    methods = []
    for m in _METHOD_RE.finditer(clean):
        open_idx = m.end() - 1
        methods.append(Method(m.group("name"), m.start(), open_idx + 1, _match_brace(clean, open_idx)))
    for m in _EXPR_METHOD_RE.finditer(clean):
        end = clean.find(";", m.end())
        methods.append(Method(m.group("name"), m.start(), m.end(), len(clean) if end == -1 else end))
    return sorted(methods, key=lambda x: x.start)
