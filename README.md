# hermesCustom

My customisations of Hermes Agent, under version control. Hermes reads most of them straight from here.

| Folder | What | How Hermes uses it |
|---|---|---|
| `skills/project-kickoff/` | Project kickoff skill (folder, notebook, board, AGENTS.md, delegated analysis) | Linked: `%LOCALAPPDATA%\hermes\skills\productivity\project-kickoff` points here (the researcher profile links to that) |
| `plugins/projects-hub/` | Projects Hub plugin, **its own git repository** (branch `local` = upstream + my changes) | Linked: `%LOCALAPPDATA%\hermes\plugins\projects-hub` points here |
| `profiles/researcher/SOUL.md` | Researcher agent instructions | Copied by `scripts/Deploy-HermesCustom.ps1` |
| `openspec/` | One proposal per change (why, what, tasks), archived when done | Not used by Hermes |
| `hermesCustom.code-workspace` | VS Code workspace, with the installed Hermes source added **read-only, for searching** | — |

## Rules

- **Never** copy the Hermes home folder here: it holds `.env`, `auth.json`, keys and chat databases. `.gitignore` blocks the usual secret files, but only my own files belong in this repo.
- **Never edit the installed Hermes source** (under `C:\Program Files\WindowsApps\...`): it is read-only and replaced by every app update. Change behaviour through skills, plugins and config only.
- After changing `plugins/projects-hub/dashboard/plugin_api.py`, restart the gateway (`hermes gateway restart`, when no Kanban card is running). After changing `desktop/plugin.js`, run the deploy script and press Ctrl+R in Hermes.

## Projects Hub updates

The plugin is pinned to my `local` branch, so Hermes's automatic plugin update no longer changes it. To take a new upstream version:

```powershell
cd plugins\projects-hub
git fetch upstream
git merge upstream/main      # resolve any conflict with my changes here, then commit
```

Then restart the gateway and run the deploy script.
