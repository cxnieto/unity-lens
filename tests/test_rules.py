import pytest

from unity_lens.rules import analyze_source


def rules_at(src: str, handler: str = "new") -> list[tuple[str, int]]:
    return [(f.rule, f.line) for f in analyze_source("A.cs", src, handler)]


@pytest.mark.parametrize("handler,expected", [("new", [("UL001", 1)]), ("both", [("UL001", 1)]), ("legacy", []), ("unknown", [])])
def test_legacy_input_depends_on_handler(handler, expected):
    assert rules_at("void Start() { var k = Input.GetKey(KeyCode.A); }", handler) == expected


def test_legacy_input_severity():
    src = "void Start() { var k = Input.GetKey(KeyCode.A); }"
    assert analyze_source("A.cs", src, "new")[0].severity == "error"
    assert analyze_source("A.cs", src, "both")[0].severity == "warning"


def test_player_input_is_not_legacy_input():
    assert rules_at("void Start() { var a = playerInput.actions; var b = PlayerInput.all; }") == []


def test_per_frame_rules_ignore_setup_methods():
    src = 'void Awake() { b = GetComponent<Rigidbody>(); var l = new List<int>(); Debug.Log(1); g = GameObject.Find("x"); }'
    assert rules_at(src) == []


def test_per_frame_rules_fire_in_update():
    src = 'void Update()\n{\n b = GetComponent<Rigidbody>();\n g = GameObject.Find("x");\n var l = new int[4];\n Debug.Log(1);\n}'
    assert rules_at(src) == [("UL002", 3), ("UL003", 4), ("UL004", 5), ("UL008", 6)]


def test_helper_called_from_update_is_per_frame():
    src = "void Update() { Step(); }\nvoid Step() { Inner(); }\nvoid Inner() { b = GetComponent<Rigidbody>(); }\nvoid Unused() { c = GetComponent<Rigidbody>(); }"
    assert rules_at(src) == [("UL002", 3)]


def test_method_named_like_update_is_not_per_frame():
    assert rules_at("void UpdateScore() { b = GetComponent<Rigidbody>(); }") == []


def test_linq_only_with_using():
    body = "void Update() { var a = items.Where(x => x).ToList(); }"
    assert rules_at(body) == []
    assert rules_at("using System.Linq;\n" + body) == [("UL004", 2)]


def test_one_finding_per_rule_per_line():
    src = "using System.Linq;\nvoid Update() { var a = new List<int>(); var b = new int[2]; var c = x.ToList(); }"
    assert rules_at(src) == [("UL004", 2)]


def test_tag_compare_both_sides_and_compare_tag_ok():
    src = 'void A(Collider c) {\n if (c.tag == "P") {}\n if ("P" != c.gameObject.tag) {}\n if (c.CompareTag("P")) {}\n}'
    assert rules_at(src) == [("UL005", 2), ("UL005", 3)]


def test_empty_messages():
    src = "void Start() { }\nvoid Update() {\n // todo\n}\nvoid Custom() { }"
    assert rules_at(src) == [("UL007", 1), ("UL007", 2)]


def test_comments_and_strings_never_trigger():
    src = 'void Update() {\n // GetComponent<A>(); Input.GetKey(KeyCode.A)\n s = "GameObject.Find(\\"x\\")";\n}'
    assert rules_at(src) == []


def test_finding_carries_code_and_fix():
    f = analyze_source("A.cs", 'void Update() {\n  SendMessage("Hit");\n}', "new")[0]
    assert f.rule == "UL006" and f.code == 'SendMessage("Hit");' and f.fix


def test_helper_behind_condition_is_not_per_frame():
    src = (
        "void Update() {\n if (pressed) Fire();\n if (open) { Open(); } else { Close(); }\n"
        " for (int i = 0; i < n; i++) { Tick(); }\n var ok = ready && Check();\n}\n"
        "void Fire() { a = GetComponent<A>(); }\nvoid Open() { a = GetComponent<A>(); }\n"
        "void Close() { a = GetComponent<A>(); }\nvoid Check() { a = GetComponent<A>(); }\n"
        "void Tick() { a = GetComponent<A>(); }"
    )
    assert rules_at(src) == [("UL002", 11)]


@pytest.mark.parametrize(
    "line",
    [
        "if (!body) body = GetComponent<Rigidbody>();",
        "if (body == null) { body = GetComponent<Rigidbody>(); mass = body.mass; }",
        "body ??= gameObject.GetComponent<Rigidbody>();",
        "if (!cam) cam = GameObject.Find(name);",
    ],
)
def test_lookup_cached_on_first_use_is_ok(line):
    assert rules_at("void Update() { " + line + " }") == []


@pytest.mark.parametrize(
    "line",
    ["if (!ready) body = GetComponent<Rigidbody>();", "if (!body) Reset(); other = GetComponent<Rigidbody>();", "if (body) body = GetComponent<Rigidbody>();"],
)
def test_guard_on_something_else_still_counts(line):
    assert rules_at("void Update() { " + line + " }") == [("UL002", 1)]


def test_helper_behind_condition_in_a_braceless_loop_is_not_per_frame():
    src = "void Update() { for (int i = 0; i < 9; i++) if (keys[i].wasPressedThisFrame) Open(i); }\nvoid Open(int i) { var l = new int[4]; }"
    assert rules_at(src) == []
