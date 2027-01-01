# UQAC Hermes plugin: for AI agents working on this repository

A Hermes plugin that runs UQAC projects through the LGGRI phases. [README.md](README.md) says what it does,
[openspec/specs/](openspec/specs/) what it must do.

## Test every change

```
python testing/launch.py check
```

About 10 seconds, in a throwaway Hermes: it cannot touch the user's Hermes, projects or screen. Run it before and
after a change. To try something by hand, use the MCP server `uqac-plugin-test` ([.mcp.json](.mcp.json)) or the HTTP
API (`python testing/launch.py serve`). [docs/TESTING.md](docs/TESTING.md) explains all three.

Never test on the user's real Hermes: no `hermes` command, no `scripts/reset-hermes.ps1`, unless the user asks.

## Where things are

| Path | What |
|---|---|
| `uqac_agent.py` | the `/uqac` commands and the tools `uqac_setup` and `uqac_project` |
| `uqac_kanban.py` | the steps of a phase on its kanban board |
| `fiche_docx.py`, `dossier_docx.py`, `affaires_docx.py` | the Word documents of phases 1, 2 and 3 |
| `docx_compare.py` | the comparison copy of two versions (Word tracked changes) and what the user wrote in it |
| `doc_review.py` | reads a deliverable for the page (unknown values, solutions, text) and keeps the page's requests |
| `step_audio.py` | the spoken summary of a step |
| `phase_video.py` | the presentation video of a finished phase: scenario, slides, rendering, ComfyUI pictures |
| `dashboard/plugin_api.py` | the routes of the UQAC Projets page |
| `desktop/plugin.js` | the UQAC Projets page |
| `agents/` | the `uqac` agent, its skills, the phases and their steps |
| `testing/` | the test harness |
| `docs/diagrams/` | the draw.io diagrams of the workflows, each with its text page (`.md`) |

## Rules

- `/uqac init` is protected: a change must not break it.
- One version, raised together at each change: `plugin.yaml`, `dashboard/manifest.json`,
  `agents/uqac/distribution.yaml`.
- What the user reads is in French; code, specs and documentation are in English.
- No silent error: code that goes on after an error calls `uqac_agent.warn` (French), which tells the user in the
  answer or on the page. A file that is not there yet is not an error.
- A new behaviour gets a check in `testing/checks.py`, and its requirement in `openspec/specs/`.
- The diagrams follow the plugin: a change to what the plugin does, its steps, commands, files or services updates, in the
  same change, every diagram in `docs/diagrams/` that shows it and the `.md` of the same name. Look in the overview
  (`1. Vue d'ensemble LGGRI`), `hermes command workflow/` and `system/`. The diagrams of phases 1 to 6
  are generated: change `scripts/phase-diagrams.py` and run it, never the `.drawio`. A workflow no diagram shows gets a new one. Look at
  the rendered result. When no diagram is concerned, say so in the answer.
- Commit or push only when the user asks.
