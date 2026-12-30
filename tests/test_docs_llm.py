import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from unity_lens import llm
from unity_lens.docs import DocIndex, rule_doc
from unity_lens.rules import analyze_source


def test_every_rule_has_a_doc():
    from unity_lens.rules import RULES

    assert all(rule_doc(r).startswith(f"# {r}") for r in RULES)


def test_retrieval_eval_floor():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parents[1] / "evals"))
    from run_evals import retrieval, score

    assert retrieval()[1]["hit3"] >= 0.9
    totals = score()[1]
    assert totals["precision"] == 1.0 and totals["recall"] >= 0.9


def test_extra_docs_folder(tmp_path):
    (tmp_path / "notes.md").write_text("# Object pooling\nReuse bullets from a pool instead of Instantiate and Destroy.")
    hit = DocIndex.build(tmp_path).search("bullet pool instantiate", 1)[0]
    assert hit["source"] == "notes.md"


def _finding():
    src = "void Update()\n{\n  var b = GetComponent<Rigidbody>();\n}"
    return analyze_source("A.cs", src, "new")[0], src


def test_explain_falls_back_without_ollama():
    f, src = _finding()
    out = llm.explain(f, src, host="http://127.0.0.1:9", timeout=2)
    assert out["model"] is None and "Ollama not reachable" in out["error"] and out["explanation"].startswith("# UL002")


def test_explain_sends_grounded_prompt():
    seen = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            body = json.dumps({"message": {"role": "assistant", "content": "<think>Is it hot?\n</think>\n\nCache it in Awake."}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        f, src = _finding()
        out = llm.explain(f, src, model="test-model", host=f"127.0.0.1:{server.server_port}")
    finally:
        server.shutdown()
    assert out["explanation"] == "Cache it in Awake." and out["model"] == "test-model"
    assert seen["stream"] is False and seen["model"] == "test-model"
    user = seen["messages"][1]["content"]
    assert "UL002" in user and "   3> " in user and "# UL002 getcomponent-per-frame" in user
