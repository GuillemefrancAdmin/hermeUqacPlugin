# hermeUqacPlugin

My customisations of Hermes Agent, under version control. Hermes reads most of them straight from here.

Coding agents: start with [AGENTS.md](AGENTS.md). What the setup must do is specified in [openspec/specs](openspec/specs) (13 capabilities, including this folder layout, deployment and the change workflow).

| Folder | What | How Hermes uses it |
|---|---|---|
| `skills/project-kickoff/` | Project kickoff skill (folder, notebook, board, AGENTS.md, delegated analysis) | Linked: `%LOCALAPPDATA%\hermes\skills\productivity\project-kickoff` points here (the researcher profile links to that) |
| `plugins/<name>/` | **Complete source of each plugin I customised** (today: `projects-hub`), with the author's history, brought in with `git subtree` | Linked: `%LOCALAPPDATA%\hermes\plugins\<name>` points here; Hermes never updates it |
| `profiles/default/SOUL.md` | Main chat agent instructions (delegates all work to other agents) | Copied by `scripts/Deploy-HermesCustom.ps1` |
| `profiles/researcher/SOUL.md` | Researcher agent instructions | Copied by `scripts/Deploy-HermesCustom.ps1` |
| `pack/hermes-pack.yaml` | **Unmodified** plugins the setup needs (SourceBook), pinned to exact author versions; `hermes-pack-extras.yaml` = optional display plugins | Used by the install script |
| `profiles/researcher/distribution.yaml` + `config.yaml` | The researcher as a Hermes profile distribution (role settings only, no model, no keys) | `hermes profile install`, via the install script |
| `profiles/specialistedo/` (SOUL.md, distribution.yaml, config.yaml) | DO/DA specialist profile (role settings only, no model, no keys) | `hermes profile install` via the install script; SOUL.md copied by `scripts/Deploy-HermesCustom.ps1` |
| `skills/redaction-do-da/` | DO/DA writing and checking skill of the specialist (its knowledge base stays in the `agentSpecialisteDo` project folder) | Linked: `profiles\specialistedo\skills\productivity\redaction-do-da` points here |
| `settings/config-set.txt` | Time limits and Kanban settings for both profiles | Applied by the install script |
| `openspec/` | One proposal per change (why, what, tasks), archived when done | Not used by Hermes |
| `hermeUqacPlugin.code-workspace` | VS Code workspace, with the installed Hermes source added **read-only, for searching** | — |

## Rules

- **Never** copy the Hermes home folder here: it holds `.env`, `auth.json`, keys and chat databases. `.gitignore` blocks the usual secret files, but only my own files belong in this repo.
- **Never edit the installed Hermes** (under `C:\Program Files\WindowsApps\...` or `%LOCALAPPDATA%\hermes`): it is read-only and replaced by every app update. Change behaviour through skills, plugins and config.
- After changing `plugins/projects-hub/dashboard/plugin_api.py`, restart the gateway (`hermes gateway restart`, when no Kanban card is running). After changing `desktop/plugin.js`, run the deploy script and press Ctrl+R in Hermes.

## Customised plugins

Each customised plugin is a normal folder of this repository: edit it, commit, push. Its full history (the author's commits, then mine) is part of this repository.

**Take the author's new version** (example for Projects Hub, `git subtree` merges it with my changes):

```powershell
git subtree pull --prefix=plugins/projects-hub https://github.com/Efendiminati/hermes-projects-hub main -m "Merge Projects Hub upstream"
```

Resolve any conflict, commit, then restart the gateway and run the deploy script.

**Customise another plugin** (example `sourcebook`; replace the URL and branch with the plugin's own):

```powershell
git subtree add --prefix=plugins/sourcebook https://github.com/abundantbeing/sourcebook main
```

Then point Hermes at it: rename `%LOCALAPPDATA%\hermes\plugins\sourcebook` (keep it as a backup), run `scripts\Install-HermesCustom.ps1 -SkipPlugins` (it links every folder under `plugins\`), and remove that plugin from `pack\hermes-pack.yaml`.
## Install on another PC

Needs Hermes Agent (started once), git and Python. In a normal PowerShell window:

```powershell
git clone https://github.com/GuillemefrancAdmin/hermesCustom D:\Github\hermesCustom
D:\Github\hermeUqacPlugin\scripts\Install-HermesCustom.ps1 -ProjectsRoot "D:\Github\hermesProject"
```

The script installs the unmodified plugins from `pack\hermes-pack.yaml`, links and enables every customised plugin under `plugins\` (Hermes asks to approve each plugin's permissions), links the kickoff skill, installs the researcher and DO specialist profiles and applies `settings/config-set.txt`. It can be run again safely. Options: `-WithExtras` for the display plugins, `-SkipPlugins`, `-ResearcherProfile <name>`, `-SpecialistProfile <name>`.

Then, by hand: choose the models (`hermes model`, `hermes -p researcher model`, `hermes -p specialistedo model`; keys are never in this repo), restart the gateway, turn the plugins on in the app (Settings > Plugins) and press Ctrl+R.

Not included, each user brings their own: model provider and keys, web search (SearXNG/Keenable), voice (TTS/STT), Tailscale and web sign-in, and all data (projects, notebooks, chats, memory).
