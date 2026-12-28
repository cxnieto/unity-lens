# unity-lens

An MCP server that lets an LLM client (Claude Desktop, Claude Code, or any MCP host) read and review a Unity project. It finds common performance and correctness problems with static rules, retrieves the matching documentation, and can explain a finding with a local model through Ollama.

Example of the tool calls a client makes for one request:

```
> analyze my project and fix the worst problem

  tool: project_info   -> Unity 6000.3.15f1, URP, input=new, 42 scripts
  tool: analyze        -> Hitbox.cs:37 UL002 GetComponent called every frame (in TryHit)
  tool: search_docs    -> kb/UL002-getcomponent-per-frame.md > Fix
  tool: read_script    -> Assets/Scripts/Hitbox.cs
```

## Why

General-purpose assistants don't know your project's settings. A call to `Input.GetKey` compiles fine and still throws at runtime if Active Input Handling is set to the new Input System only. unity-lens reads `ProjectSettings/`, `Packages/manifest.json` and every script under `Assets/`, so the model reviews your code against your project's actual settings, not generic advice.

## Tools

| Tool | What it does |
|---|---|
| `project_info` | Unity version, render pipeline, Active Input Handling, packages, script count |
| `list_scripts` | Every script under `Assets/` with line count and declared types |
| `read_script` | Source of one script (paths are confined to the project) |
| `find_references` | Every line that mentions a C# identifier |
| `analyze` | Runs the rules on the project or one script, filtered by severity |
| `list_rules` | Rules with severity and fix |
| `search_docs` | BM25 search over the rule docs plus an optional folder of your own docs |
| `explain_finding` | Asks a local Ollama model to explain one finding, grounded in the rule doc and the surrounding code |

## Rules

| ID | Severity | Detects |
|---|---|---|
| UL001 | error | `UnityEngine.Input` when Active Input Handling is the new Input System only (warning when set to Both) |
| UL002 | warning | `GetComponent` family called every frame |
| UL003 | warning | `GameObject.Find` / `FindObjectOfType` family called every frame |
| UL004 | warning | Per-frame heap allocations: new collections or arrays, LINQ, string interpolation |
| UL005 | info | `.tag ==` comparisons instead of `CompareTag` |
| UL006 | info | `SendMessage` / `BroadcastMessage` |
| UL007 | info | Empty `Update`, `Start` and other Unity messages |
| UL008 | info | `Debug.Log` every frame |

"Every frame" means inside `Update`, `FixedUpdate`, `LateUpdate`, `OnGUI`, the `Stay` physics callbacks, and any helper in the same file that these call on every run. Calls inside an `if`, `else`, `switch`, lambda or short-circuit expression are not followed, because they usually run once (on a button press or a state change). Loops are followed.

Comments and string literals are blanked out before matching, so commented-out code never produces findings.

## Install

With [uv](https://docs.astral.sh/uv/), one line and no folder to keep:

```powershell
uv tool install git+https://github.com/cxnieto/unity-lens
```

To change it, clone it. It requires Python 3.11+:

```powershell
git clone https://github.com/cxnieto/unity-lens
cd unity-lens
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

### Claude Code

```powershell
claude mcp add --env UNITY_LENS_PROJECT=C:\Path\To\MyGame --transport stdio unity-lens -- unity-lens-mcp
```

### Claude Desktop

Add this to `claude_desktop_config.json`, using the full path to the `unity-lens-mcp` executable. `uv tool dir --bin` says where it is; in a clone it is inside the virtual environment:

```json
{
  "mcpServers": {
    "unity-lens": {
      "command": "C:\\Path\\To\\unity-lens\\.venv\\Scripts\\unity-lens-mcp.exe",
      "env": { "UNITY_LENS_PROJECT": "C:\\Path\\To\\MyGame" }
    }
  }
}
```

`project_path` can also be passed on each tool call, so one server can review several projects.

### Optional settings

| Variable | Default | Used for |
|---|---|---|
| `UNITY_LENS_PROJECT` | none | Default project for every tool |
| `UNITY_LENS_DOCS` | none | Extra folder of `.md`/`.txt` docs to index with the rule docs |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server for `explain_finding` |
| `UNITY_LENS_MODEL` | `qwen2.5` | Ollama model for `explain_finding` |

If Ollama isn't running, `explain_finding` returns the rule doc and says why, instead of failing.

## Command line

```powershell
unity-lens analyze C:\Path\To\MyGame
unity-lens analyze C:\Path\To\MyGame --json --min-severity warning
unity-lens analyze . --fail-on error      # exit code 1 for CI
unity-lens rules
unity-lens docs "garbage collection spikes from LINQ"
```

## Evaluation

`python evals/run_evals.py` scores the analyzer against `evals/fixtures/SampleProject`, a small Unity project where every real issue is labeled with an `// expect: ULxxx` comment. Labels are comments, and the analyzer blanks comments before matching, so they can't influence detection. The fixture also contains clean code written to look suspicious: commented-out calls, `Input.GetKey` inside a string, `PlayerInput`, `GetComponent` in `Awake`, and helpers called behind a button press.

| Rule | TP | FP | FN | Precision | Recall |
|---|---|---|---|---|---|
| UL001 legacy-input | 3 | 0 | 0 | 1.00 | 1.00 |
| UL002 getcomponent-per-frame | 4 | 0 | 0 | 1.00 | 1.00 |
| UL003 find-per-frame | 1 | 0 | 0 | 1.00 | 1.00 |
| UL004 alloc-per-frame | 4 | 0 | 2 | 1.00 | 0.67 |
| UL005 tag-compare | 2 | 0 | 0 | 1.00 | 1.00 |
| UL006 send-message | 2 | 0 | 0 | 1.00 | 1.00 |
| UL007 empty-unity-message | 1 | 0 | 0 | 1.00 | 1.00 |
| UL008 log-per-frame | 1 | 0 | 0 | 1.00 | 1.00 |
| **Total** | **18** | **0** | **2** | **1.00** | **0.90** |

Doc retrieval: 15 natural-language questions, each with one correct rule doc. Hit@1 15/15, Hit@3 15/15.

The two misses are known limitations (see below). The fixture and the retrieval questions were written by the same person who wrote the rules, so these numbers mainly guard against regressions. The test below on real code is the more honest measure.

### On real projects

I ran the analyzer on two of my own Unity 6 games, [Moonfletch](https://github.com/cxnieto/Moonfletch) (45 scripts) and [Smorcery](https://github.com/cxnieto/Smorcery) (42 scripts), and reviewed every finding by hand.

| Version | Findings | Correct | False positives |
|---|---|---|---|
| First version: followed every helper called from `Update` | 9 | 2 | 7 |
| Current: only helpers called outside conditionals | 2 | 2 | 0 |

All seven false positives had the same cause. Methods like `Fire()` or `Shoot()` are called from `Update`, but only inside `if (action.WasPressedThisFrame())` or a state check, so they run once and not every frame. That case is now part of the fixture and the unit tests. The two remaining findings are real: a `GetComponent<Image>()` inside a loop in a menu's `Update`, and a `GetComponentInParent<Health>()` that runs on every `OnTriggerStay2D` step.

Later I ran it on twelve of my Unity 6 games (316 scripts) and reviewed every finding again:

| Version | Findings | Correct | False positives |
|---|---|---|---|
| Before | 19 | 14 | 5 |
| Current: knows lookups cached on first use, and conditions inside loops without braces | 16 | 14 | 2 |

The two false positives left are lookups inside an `if` in `Update` that only runs when an event happens. Static matching can't tell that from a condition that holds most frames, so they stay reported.

Earlier, the fixture eval had already caught a bug in the first version: verbatim interpolated strings (`$@"..."`) were not detected as allocations.

## Limitations

- Pattern matching on cleaned source, not a C# compiler. It doesn't resolve types, so a user type named `List` or a helper in another class isn't understood.
- Helper calls are followed only within the same file, up to three levels.
- Not detected yet: allocations inside coroutine loops (`while (true) { ...; yield return null; }`) and string concatenation with `+`.
- `explain_finding` quality depends on the local model. Its prompt and fallback are tested with a stub server, but its answers are not scored by the evals.

## Development

```powershell
pytest -q
ruff check . ; ruff format --check .
python evals/run_evals.py --write   # updates evals/results.md
```

CI runs lint, tests and evals on Windows and Ubuntu with Python 3.11 and 3.13.

## License

MIT
