"""Static rules for common Unity C# performance and correctness problems."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from functools import cached_property

from .csharp import LineIndex, Method, find_methods, sanitize
from .project import UnityProject

SEVERITIES = ("info", "warning", "error")
PER_FRAME = re.compile(r"^(Update|FixedUpdate|LateUpdate|OnGUI|OnTriggerStay(2D)?|OnCollisionStay(2D)?)$")
MESSAGES = {"Awake", "Start", "Update", "FixedUpdate", "LateUpdate", "OnEnable", "OnDisable", "OnGUI"}


@dataclass(frozen=True)
class Rule:
    id: str
    name: str
    severity: str
    summary: str
    fix: str


@dataclass(frozen=True)
class Finding:
    rule: str
    name: str
    severity: str
    script: str
    line: int
    message: str
    code: str
    fix: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Context:
    script: str
    raw: str
    clean: str
    lines: list[str]
    index: LineIndex
    methods: list[Method]
    input_handler: str

    @cached_property
    def per_frame(self) -> list[Method]:
        """Per-frame callbacks plus same-file helpers they call on every run (outside conditionals), up to three calls deep."""
        by_name = {m.name: m for m in self.methods}
        hot = {m.name for m in self.methods if PER_FRAME.match(m.name)}
        frontier = set(hot)
        for _ in range(3):
            called = set()
            for name in frontier:
                m = by_name[name]
                for c in CALL.finditer(self.clean, m.body_start, m.body_end):
                    if c.group(1) in by_name and c.group(1) not in hot and always_runs(self.clean, m.body_start, c.start()):
                        called.add(c.group(1))
            hot |= called
            frontier = called
        return [m for m in self.methods if m.name in hot]


CALL = re.compile(r"(?<![\w.])([A-Za-z_]\w*)\s*\(")
_CONDITIONAL_HEAD = re.compile(r"\b(if|switch|catch)\s*$")
_LOOP_HEAD = re.compile(r"\b(for|foreach|while)\s*$")


def _block_kind(clean: str, start: int, brace: int) -> str:
    before = clean[start:brace].rstrip()
    if before.endswith(")"):
        depth, k = 0, len(before) - 1
        while k >= 0:
            depth += {")": 1, "(": -1}.get(before[k], 0)
            if depth == 0:
                break
            k -= 1
        head = before[:k]
        if _CONDITIONAL_HEAD.search(head):
            return "conditional"
        return "loop" if _LOOP_HEAD.search(head) else "plain"
    if before.endswith(("else", "=>")):
        return "conditional"
    return "plain"


def always_runs(clean: str, start: int, pos: int) -> bool:
    """True if the code at pos runs every time the enclosing method body (starting at start) runs, loops included."""
    stack = []
    for k in range(start, pos):
        if clean[k] == "{":
            stack.append(_block_kind(clean, start, k))
        elif clean[k] == "}" and stack:
            stack.pop()
    if "conditional" in stack:
        return False
    stmt_start = max(clean.rfind(ch, start, pos) for ch in ";{}") + 1
    stmt = clean[max(stmt_start, start) : pos].strip()
    return not (re.search(r"\b(if|else|case|default|switch)\b", stmt) or re.search(r"\?|&&|\|\||=>", stmt))


_NULL_GUARD = re.compile(r"\bif\s*\(\s*(?:!\s*(\w+)|(\w+)\s*(?:==|is)\s*null)\s*\)\s*\{?[^{}]*$")


def _cached_once(clean: str, start: int, pos: int) -> bool:
    """True for a lookup that only runs while its field is still empty: `if (!body) body = ...` or `body ??= ...`."""
    before = clean[start:pos]
    target = re.search(r"(\w+)\s*(\?\?)?=\s*[\w.]*$", before)
    if not target:
        return False
    guard = _NULL_GUARD.search(before)
    return bool(target.group(2)) or bool(guard) and target.group(1) in guard.groups()


RULES: dict[str, Rule] = {}
_CHECKS: dict[str, Callable[[Context], Iterator[tuple[int, str]]]] = {}


def rule(id: str, name: str, severity: str, summary: str, fix: str):
    def wrap(fn):
        RULES[id] = Rule(id, name, severity, summary, fix)
        _CHECKS[id] = fn
        return fn

    return wrap


def _in_bodies(ctx: Context, methods: list[Method], pattern: re.Pattern) -> Iterator[tuple[int, str]]:
    for m in methods:
        for hit in pattern.finditer(ctx.clean, m.body_start, m.body_end):
            yield hit.start(), m.name


def _lookups(ctx: Context, pattern: re.Pattern) -> Iterator[tuple[int, str]]:
    for m in ctx.per_frame:
        for hit in pattern.finditer(ctx.clean, m.body_start, m.body_end):
            if not _cached_once(ctx.clean, m.body_start, hit.start()):
                yield hit.start(), m.name


LEGACY_INPUT = re.compile(
    r"(?<![\w.])(?:UnityEngine\.)?Input\.(?:GetKey|GetKeyDown|GetKeyUp|GetAxis|GetAxisRaw|GetButton|GetButtonDown"
    r"|GetButtonUp|GetMouseButton|GetMouseButtonDown|GetMouseButtonUp|GetTouch|mousePosition|mouseScrollDelta"
    r"|touchCount|anyKey|anyKeyDown|inputString|acceleration)\b"
)


@rule(
    "UL001",
    "legacy-input",
    "error",
    "UnityEngine.Input used in a project whose Active Input Handling is the new Input System only.",
    "Read input through UnityEngine.InputSystem (InputAction, Keyboard.current, Mouse.current).",
)
def _legacy_input(ctx: Context):
    if ctx.input_handler not in ("new", "both"):
        return
    for hit in LEGACY_INPUT.finditer(ctx.clean):
        yield hit.start(), "both" if ctx.input_handler == "both" else ""


GET_COMPONENT = re.compile(r"\bGetComponents?(?:InChildren|InParent)?\s*(?:<|\()")


@rule(
    "UL002",
    "getcomponent-per-frame",
    "warning",
    "GetComponent called every frame.",
    "Cache the component in a field during Awake or Start.",
)
def _get_component(ctx: Context):
    yield from _lookups(ctx, GET_COMPONENT)


FIND = re.compile(
    r"\b(?:GameObject\.(?:Find|FindWithTag|FindGameObjectWithTag|FindGameObjectsWithTag)"
    r"|FindObjectOfType|FindObjectsOfType|FindFirstObjectByType|FindAnyObjectByType|FindObjectsByType)\s*(?:<|\()"
)


@rule(
    "UL003",
    "find-per-frame",
    "warning",
    "Scene search (GameObject.Find / FindObjectOfType family) called every frame.",
    "Look the object up once and keep the reference, or assign it in the Inspector.",
)
def _find(ctx: Context):
    yield from _lookups(ctx, FIND)


ALLOC = re.compile(r"\bnew\s+(?:List|Dictionary|HashSet|Queue|Stack|LinkedList)\s*<|\bnew\s+[A-Za-z_][\w.]*\s*\[|\$@?\"|@\$\"")
LINQ = re.compile(r"\.\s*(?:Where|Select|SelectMany|OrderBy|OrderByDescending|ToList|ToArray|ToDictionary|Any|FirstOrDefault|Distinct|GroupBy)\s*(?:<[^>()]*>)?\s*\(")


@rule(
    "UL004",
    "alloc-per-frame",
    "warning",
    "Heap allocation every frame (new collection or array, LINQ, or string interpolation), which feeds the GC.",
    "Reuse a preallocated collection, replace LINQ with a loop, and build strings only when they change.",
)
def _alloc(ctx: Context):
    yield from _in_bodies(ctx, ctx.per_frame, ALLOC)
    if re.search(r"^\s*using\s+System\.Linq\s*;", ctx.clean, re.M):
        yield from _in_bodies(ctx, ctx.per_frame, LINQ)


TAG = re.compile(r"\.tag\s*[!=]=|[!=]=\s*[\w.]*\.tag\b")


@rule(
    "UL005",
    "tag-compare",
    "info",
    "Comparing .tag with == allocates a new string on every call.",
    'Use CompareTag("Tag").',
)
def _tag(ctx: Context):
    for hit in TAG.finditer(ctx.clean):
        yield hit.start(), ""


SEND = re.compile(r"\b(?:SendMessage|SendMessageUpwards|BroadcastMessage)\s*\(")


@rule(
    "UL006",
    "send-message",
    "info",
    "SendMessage/BroadcastMessage resolves methods by name through reflection: slow and not refactor-safe.",
    "Call the method on a typed reference, or use an interface, C# event or UnityEvent.",
)
def _send(ctx: Context):
    for hit in SEND.finditer(ctx.clean):
        yield hit.start(), ""


@rule(
    "UL007",
    "empty-unity-message",
    "info",
    "Empty Unity message method: the engine still calls it.",
    "Delete the empty method.",
)
def _empty(ctx: Context):
    for m in ctx.methods:
        if m.name in MESSAGES and not ctx.clean[m.body_start : m.body_end].strip():
            yield m.start, m.name


LOG = re.compile(r"\bDebug\.Log(?:Warning|Error|Format)?\s*\(")


@rule(
    "UL008",
    "log-per-frame",
    "info",
    "Debug.Log every frame: it allocates, captures a stack trace and still runs in builds.",
    "Log on change only, or wrap it in a [Conditional] helper that is stripped from release builds.",
)
def _log(ctx: Context):
    yield from _in_bodies(ctx, ctx.per_frame, LOG)


def _message(r: Rule, extra: str) -> str:
    if r.id == "UL001" and extra == "both":
        return "UnityEngine.Input used while Active Input Handling is 'Both'; migrate before switching to the new system only."
    if extra and r.id != "UL001":
        return f"{r.summary} (in {extra})"
    return r.summary


def analyze_source(script: str, raw: str, input_handler: str = "unknown", rules: set[str] | None = None) -> list[Finding]:
    clean = sanitize(raw)
    ctx = Context(script, raw, clean, raw.splitlines(), LineIndex(clean), find_methods(clean), input_handler)
    findings: dict[tuple[str, int], Finding] = {}
    for rid, check in _CHECKS.items():
        if rules and rid not in rules:
            continue
        r = RULES[rid]
        for offset, extra in check(ctx):
            line = ctx.index.line_of(offset)
            severity = "warning" if rid == "UL001" and extra == "both" else r.severity
            code = ctx.lines[line - 1].strip() if line <= len(ctx.lines) else ""
            findings.setdefault((rid, line), Finding(rid, r.name, severity, script, line, _message(r, extra), code, r.fix))
    return sorted(findings.values(), key=lambda f: (f.line, f.rule))


def analyze_project(project: UnityProject, min_severity: str = "info", scripts: list[str] | None = None) -> list[Finding]:
    floor = SEVERITIES.index(min_severity)
    out = []
    for s in scripts or project.scripts:
        out += [f for f in analyze_source(s, project.read(s), project.input_handler) if SEVERITIES.index(f.severity) >= floor]
    return out
