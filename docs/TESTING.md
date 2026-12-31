# Testing the plugin

The harness in `testing/` runs this repository's code in a throwaway Hermes. An AI agent, or a person, can use it in
three ways:

| Way | Start | For |
|---|---|---|
| Checks | `python testing/launch.py check` | knowing in about 10 seconds whether the plugin still works |
| MCP server | `.mcp.json` (Claude Code) or `.vscode/mcp.json` (VS Code) starts it | an AI agent trying things step by step |
| HTTP API | `python testing/launch.py serve`, then <http://127.0.0.1:8765/docs> | scripts, curl, any other client |

It needs an installed Hermes, whose Python environment and modules it uses, and any Python 3.9 or later to start it.
If it finds no environment, set `UQAC_TEST_PYTHON` to the Python of the right one.

## Checks

```
python testing/launch.py check                   all of them
python testing/launch.py check step_gate phases  only these
python testing/launch.py check --list            what each one proves
python testing/launch.py check --json            the report as JSON
```

The exit code is 0 when all pass, 1 when one fails, 2 when it could not run. A failure shows what was expected, what
the plugin answered, and the lines that led there.

To add a check, write a function with `@check` in [`testing/checks.py`](../testing/checks.py). It receives an empty
sandbox.

## MCP tools

| Tool | What it does |
|---|---|
| `guide` | this document |
| `info` | the sandbox's folders, the plugin's version, tools and commands |
| `reset` | an empty Hermes, and the plugin's current code loaded again |
| `plugin_tool_schema`, `call_plugin_tool` | read and call `uqac_project` and `uqac_setup`, as the uqac agent does |
| `uqac_command` | type `/uqac …` in a chat: the answer, and the prompts it starts agent replies with |
| `dashboard_routes`, `dashboard_api` | list and call the routes of the UQAC Projets page |
| `create_test_project` | a project, with its folder (for the tools) and its id (for the routes) |
| `sample_document` | complete fields for `write_fiche`, `write_dossier` and `write_affaires` |
| `list_files`, `read_file`, `write_file` | the sandbox's files; `read_file` also reads Word documents |
| `answer_next_dialog` | what the user chooses in the next file or folder dialog |
| `outside_calls` | what the plugin tried to do outside the sandbox |
| `run_checks` | the checks above, in their own process |

After editing the plugin's code, call `reset`: the server keeps the old code until then. After editing `testing/`
itself, restart the server. `run_checks` always uses the current code.

## HTTP API

The plugin's own routes are where Hermes mounts them, `/api/plugins/uqac-project-management/`. The harness adds:

| Route | Same as the MCP tool |
|---|---|
| `GET /test/guide`, `GET /test/info`, `POST /test/reset` | `guide`, `info`, `reset` |
| `GET /test/tools`, `POST /test/tool/{name}` | `plugin_tool_schema`, `call_plugin_tool` (the body is the arguments) |
| `POST /test/command` `{"text": "/uqac help"}` | `uqac_command` |
| `POST /test/project` `{"name": "Essai"}` | `create_test_project` |
| `GET /test/sample/{name}` | `sample_document` |
| `GET /test/files`, `GET /test/file?path=`, `POST /test/file` | `list_files`, `read_file`, `write_file` |
| `POST /test/dialog` `{"path": "…"}` | `answer_next_dialog` |
| `GET /test/calls`, `POST /test/check` | `outside_calls`, `run_checks` |

It listens on this computer only, and refuses requests from web pages of other sites.

## A session, step by step

1. `create_test_project` gives `folder` and `id`.
2. `call_plugin_tool` `uqac_project` `{"action": "resume", "project": folder}` shows the steps and their keys.
3. To finish a step, send what the agent sends once the user has agreed:
   - `{"action": "step_summary", "project": folder, "card": "initialisation", "summary": "…", "audio": "…"}`
   - `{"action": "card_done", "project": folder, "card": "initialisation", "summary": "…",
     "gate": "Accepter et continuer"}`
4. `dashboard_api` `GET /workspace/{id}/phases` shows what the page would show.
5. `sample_document` `fiche`, then `{"action": "write_fiche", "project": folder, "fiche": …}`, then `read_file` on
   the .docx.

Tool answers are text: a line starting with `✓` succeeded, `✗` failed, `⚠` needs attention.

## What is real and what is not

Real: all of the plugin's code, and Hermes's projects, kanban boards and kanban routes.

Simulated:

- file and folder dialogs: `answer_next_dialog` answers; without an answer, the user closed the dialog;
- the voice: the .mp3 is a stub, its .txt transcript is real;
- SourceBook: notebooks in memory; web pages are not fetched;
- the phase videos: a small stand-in .mp4 and lengths computed from the text, without Node.js, browser or FFmpeg
  (`sb.renderer()` installs the stand-in, `sb.speech_rate` and `sb.program_fails` simulate a long narration or a failure).
  ComfyUI is a stand-in the check starts on this computer. No check proves that the real renderer works:
  `python testing/render_sample.py` does, with the renderer installed by `/uqac init video`;
- opening a file, a folder or Word: only recorded in `outside_calls`.

Refused, and recorded in `outside_calls`: starting any program, reaching the network, and writing outside the
sandbox. So installing an agent or a plugin, updating, and restarting Hermes Desktop answer with a failure here. The
guard prevents accidents; it does not contain hostile code.

Not covered, to test in a real Hermes:

- the installs and the restart of `/uqac init`, from a fresh Hermes (`scripts/reset-hermes.ps1`, which resets the
  Hermes of this computer: only when its user asks);
- how the UQAC Projets page looks and reacts (`desktop/plugin.js`);
- what the model does with the agent's instructions and skills.
