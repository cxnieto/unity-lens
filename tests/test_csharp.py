from unity_lens.csharp import LineIndex, find_methods, sanitize


def test_sanitize_blanks_comments_and_literals_but_keeps_layout():
    src = 'a(); // Input.GetKey\n/* x\ny */ s = "GetComponent<T>()"; c = \'"\';\nv = @"C:\\""path"; i = $"{n}";'
    out = sanitize(src)
    assert len(out) == len(src)
    assert out.count("\n") == src.count("\n")
    assert "Input" not in out and "GetComponent" not in out and "path" not in out
    assert 'i = $"' in out


def test_escaped_quotes_do_not_end_string():
    out = sanitize('x = "a \\" GameObject.Find(\\"b\\")"; y();')
    assert "Find" not in out and "y();" in out


def test_find_methods_block_and_expression_bodies():
    clean = sanitize("class A {\n void Update() { if (x) { y(); } }\n void Awake() => z();\n IEnumerator Run(int n) { yield return null; }\n}")
    methods = {m.name: m for m in find_methods(clean)}
    assert set(methods) == {"Update", "Awake", "Run"}
    assert methods["Update"].body(clean).strip() == "if (x) { y(); }"
    assert methods["Awake"].body(clean).strip() == "z()"


def test_line_index():
    idx = LineIndex("a\nbb\nccc")
    assert [idx.line_of(o) for o in (0, 2, 5, 7)] == [1, 2, 3, 3]
