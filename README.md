# hermesCustom

My customisations of Hermes Agent, under version control. Hermes reads most of them straight from here.

| Folder | What | How Hermes uses it |
|---|---|---|
| `skills/project-kickoff/` | Project kickoff skill (folder, notebook, board, AGENTS.md, delegated analysis) | Linked: `%LOCALAPPDATA%\hermes\skills\productivity\project-kickoff` points here (the researcher profile links to that) |
| `plugins/projects-hub/` | Projects Hub plugin, **its own git repository** (branch `local` = upstream + my changes) | Linked: `%LOCALAPPDATA%\hermes\plugins\projects-hub` points here |
| `profiles/researcher/SOUL.md` | Researcher agent instructions | Copied by `scripts/Deploy-HermesCustom.ps1` |
| `pack/hermes-pack.yaml` | Plugins the setup needs (Projects Hub, SourceBook), pinned to exact versions; `hermes-pack-extras.yaml` = optional display plugins | Used by the install script |
| `plugins/projects-hub.local.patch` | My Projects Hub changes as one patch on top of the pinned author version | Used by the install script |
| `profiles/researcher/distribution.yaml` + `config.yaml` | The researcher as a Hermes profile distribution (role settings only, no model, no keys) | `hermes profile install`, via the install script |
| `settings/config-set.txt` | Time limits and Kanban settings for both profiles | Applied by the install script |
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

After any change to Projects Hub, refresh the patch the installer uses (and update the `ref` in `pack/hermes-pack.yaml` if you merged a newer upstream):

```powershell
git -C plugins\projects-hub diff --binary --output=..\projects-hub.local.patch upstream/main local
git -C plugins\projects-hub rev-parse upstream/main   # this is the ref for pack\hermes-pack.yaml
```

## Install on another PC

Needs Hermes Agent (started once), git and Python. In a normal PowerShell window:

```powershell
git clone <url of this repository> D:\Github\hermesCustom
D:\Github\hermesCustom\scripts\Install-HermesCustom.ps1 -ProjectsRoot "D:\Github\hermesProject"
```

The script installs Projects Hub and SourceBook (Hermes asks to approve each plugin's permissions), applies my Projects Hub changes, links the kickoff skill, installs the researcher profile and applies `settings/config-set.txt`. It can be run again safely. Options: `-WithExtras` for the display plugins, `-SkipPlugins`, `-ResearcherProfile <name>`.

Then, by hand: choose the models (`hermes model`, `hermes -p researcher model`; keys are never in this repo), restart the gateway, turn the plugins on in the app (Settings > Plugins) and press Ctrl+R.

Not included, each user brings their own: model provider and keys, web search (SearXNG/Keenable), voice (TTS/STT), Tailscale and web sign-in, and all data (projects, notebooks, chats, memory).
