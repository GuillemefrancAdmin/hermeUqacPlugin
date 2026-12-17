# repository-layout Specification

## Purpose
Defines the folder setup decided for hermeUqacPlugin: what lives where in this repository, how Hermes Agent reaches each piece on the machine, and what must never be stored here. Any coding agent working in this repository must keep this layout.

## Requirements

### Requirement: One repository for all customisations
All customisations of Hermes Agent SHALL live in this one git repository (on this PC `D:\Github\hermesCustom`, remote `GuillemefrancAdmin/hermesCustom`, private, branch `main`), with the folders listed in « Repository layout » (Reference).

New kinds of customisation SHALL get a folder following this pattern, and this spec SHALL be updated in the same change.

#### Scenario: Adding a second customised plugin
- **WHEN** a coding agent needs to change the SourceBook plugin
- **THEN** it brings SourceBook in as `plugins/sourcebook` with `git subtree add`, links it, removes it from `pack/hermes-pack.yaml`, and does not edit the copy under the Hermes home

#### Scenario: Looking for the Hermes source
- **WHEN** a coding agent needs to read or change Hermes's own code
- **THEN** it uses `hermes-agent/` in this repository, a git subtree of NousResearch/hermes-agent

### Requirement: Hermes reads the repository through links
Hermes SHALL reach skills and plugins through Windows junctions, so an edit in the repository is the edit Hermes runs (« Links from the Hermes home » in Reference).

#### Scenario: Editing a linked skill
- **WHEN** `skills/project-kickoff/SKILL.md` is edited in the repository
- **THEN** the next agent turn in Hermes uses the new text, with no copy step

#### Scenario: Files Hermes cannot read through a link
- **WHEN** the default profile's and the researcher's `SOUL.md` or the Projects Hub desktop page (`plugins/projects-hub/desktop/plugin.js`) change
- **THEN** `scripts/Deploy-HermesCustom.ps1` copies them into the Hermes home

#### Scenario: API-only plugin linked through the home
- **WHEN** `plugins/uqac-project-management/dashboard/plugin_api.py` changes in the repository
- **THEN** a gateway restart picks up the change through the link (no desktop page)

#### Scenario: Copying a SOUL.md into a profile
- **WHEN** `profiles/researcher/SOUL.md` or `profiles/specialistedo/SOUL.md` is edited
- **THEN** the deploy script copies it into that profile's home before it takes effect

### Requirement: Which skills live in the repository
Every skill that exists only on this PC SHALL be in `skills/` and linked into the profiles that use it. A skill shipped with Hermes and modified here SHALL be in `skills/` as the stock copy plus a separate commit with the change, and SHALL be copied by the deploy script, not linked. Hub skills SHALL be listed by identifier in `skills/hub-skills.txt`, not copied. Skills shipped unmodified with Hermes and skills imported from other tools SHALL stay out (« Skill sources » in Reference).

#### Scenario: Agent creates a new skill
- **WHEN** an agent or the user creates a new skill in Hermes
- **THEN** it is moved into `skills/<name>`, the Hermes folder is replaced by a link to it (original kept in `backups`), and the installer links it too

#### Scenario: Skill installed from a hub
- **WHEN** the user installs a skill with `hermes skills install <identifier>`
- **THEN** a line `<identifier> <profiles>` is added to `skills/hub-skills.txt`

#### Scenario: Bundled skill edited
- **WHEN** `hermes skills list-modified` shows a skill shipped with Hermes as modified
- **THEN** its stock copy and the change are committed to `skills/<name>` and the deploy script copies it into each profile

### Requirement: Hermes's own code is read-only reference
The installed Hermes (under `C:\Program Files\WindowsApps\…` and the copies under `%LOCALAPPDATA%\hermes`) SHALL only be read, never edited. The Hermes source copy in `hermes-agent/` MAY be edited and built, but only for changes a plugin, skill, profile or setting cannot make; each such edit SHALL be marked with a `local patch <yyyy-MM-dd>` comment.

#### Scenario: Need to change Hermes behaviour
- **WHEN** a feature requires behaviour Hermes does not have
- **THEN** it is implemented in a plugin, skill, profile or setting in this repository if that is possible, and only otherwise in `hermes-agent/`, with a `local patch` comment

#### Scenario: Editing the installed Hermes
- **WHEN** a fix seems to need a change under `%LOCALAPPDATA%\hermes\hermes-agent` or `C:\Program Files\WindowsApps`
- **THEN** the change is made in `hermes-agent/` of this repository instead, and the installed files stay untouched

### Requirement: Never inside the repository
The repository SHALL NOT contain the Hermes home folder or anything from it other than the files listed above: no `.env`, `auth.json`, `credentials/`, keys, tokens, passwords or password hashes, databases (`*.db`), sessions, memories, Kanban boards, SourceBook notebooks, project data, Hermes install records (`.hermes-catalog.json`), or files generated with local machine details (`.github/copilot-*.md`). `.gitignore` SHALL block these.

#### Scenario: Copying a config file
- **WHEN** a setting from `%LOCALAPPDATA%\hermes\config.yaml` is needed elsewhere
- **THEN** only that key goes into `settings/config-set.txt` or a profile's role config, never the whole config file

### Requirement: Backups outside the repository
Before replacing or deleting a file of the live Hermes installation, a timestamped copy SHALL be kept in `%LOCALAPPDATA%\hermes\backups` (name `<what>.before-<reason>-<yyyyMMdd-HHmmss>`). The repository's git history is the backup for repository files.

#### Scenario: Replacing a plugin folder by a link
- **WHEN** the installer turns an installed plugin folder into a link
- **THEN** the original folder is first moved aside with a timestamp

### Requirement: Hermes source pinned to the installed version
`hermes-agent/` SHALL hold NousResearch/hermes-agent with its full upstream history, at the release tag installed on this PC (first added at `v1.0.2`). The tag it is at SHALL be named in the commit that adds or updates it.

#### Scenario: Checking which Hermes version the copy is
- **WHEN** someone needs the version of `hermes-agent/`
- **THEN** the latest commit message touching `hermes-agent/` names the upstream tag it was taken from

## Reference

### Repository layout

| Path | Holds |
|---|---|
| `plugins/<name>/` | Complete source of each customised Hermes plugin (git subtree, with the author's history) |
| `skills/<name>/` | Hermes skills written or customised here (SKILL.md, scripts/, templates/) |
| `profiles/<name>/` | Hermes profile distributions (SOUL.md, distribution.yaml, role-only config.yaml); `profiles/default/` holds only the main agent's SOUL.md |
| `settings/config-set.txt` | Hermes settings applied with `hermes config set`, one `key value` per line |
| `pack/*.yaml` | Hermes plugin packs: unmodified plugins pinned to exact commits |
| `scripts/` | Install-HermesCustom.ps1 (install on a PC), Deploy-HermesCustom.ps1 (copy files Hermes cannot link), Build-HermesDesktop.ps1 (build and sign my own Hermes desktop MSIX from `hermes-agent/`, in the build checkout `C:\hsb`) |
| `openspec/` | Specs (`specs/<capability>/spec.md`), change proposals (`changes/`), archive, config |
| `.agents/`, `.claude/` | OpenSpec workflow skills for coding agents (generated by `openspec init/update`) |
| `hermes-agent/` | Hermes Agent source (NousResearch/hermes-agent), git subtree with full history, at the installed release tag; editable and buildable (`apps/desktop`: `pnpm run build`, `pnpm run dist`) |
| `hermeUqacPlugin.code-workspace` | VS Code workspace: this repo + the installed Hermes source, read-only |
| `AGENTS.md`, `CLAUDE.md`, `README.md` | Orientation for coding agents (`CLAUDE.md` imports `AGENTS.md`); human overview and install steps |

### Links from the Hermes home

| Hermes path (`%LOCALAPPDATA%\hermes\…`) | Points to |
|---|---|
| `skills\productivity\project-kickoff` | `<repo>\skills\project-kickoff` |
| `profiles\researcher\skills\productivity\project-kickoff` | the skill link above (or the repo folder) |
| `skills\idea-workflow` | `<repo>\skills\idea-workflow` |
| `profiles\researcher\skills\idea-workflow` | `<repo>\skills\idea-workflow` |
| `plugins\projects-hub` | `<repo>\plugins\projects-hub` |
| `plugins\uqac-project-management` | `<repo>\plugins\uqac-project-management` |
| `profiles\specialistedo\skills\productivity\redaction-do-da` | `<repo>\skills\redaction-do-da` |
| `profiles\specialistedo\skills\productivity\project-kickoff` | `<repo>\skills\project-kickoff` |
| `profiles\specialistedo\plugin-data\sourcebook\notebooks` | `plugin-data\sourcebook\notebooks` of the default profile (not the repository) |

Copied by `scripts/Deploy-HermesCustom.ps1` (not linked): `profiles/default/SOUL.md` (to `SOUL.md` in the Hermes home), `profiles/researcher/SOUL.md`, `profiles/specialistedo/SOUL.md`, `plugins/projects-hub/desktop/plugin.js`, and every file of `skills/grounded-citations/` into `skills\research\grounded-citations\` of the default and researcher profiles.

### Skill sources

| Source (as `hermes skills list` shows it) | In this repository | Today |
|---|---|---|
| Only on this PC (written here or added by hand) | `skills/<name>/`, linked | `project-kickoff`, `idea-workflow` (4 skills), `redaction-do-da` (specialistedo profile) |
| Shipped with Hermes, modified here (`hermes skills list-modified`) | `skills/<name>/`: stock commit + change commit, copied by deploy | `grounded-citations` (script path through `HERMES_HOME`) |
| Installed from a hub (`hub`, `official`, `clawhub`) | One line in `skills/hub-skills.txt` | 12 skills |
| Shipped with Hermes, unmodified (`builtin`) | Not stored: Hermes provides them | 39 skills on 2026-12-15 |
| Imported from other tools (`openbot-imports/`, `claude-code-imports/`) | Not stored: copies of other tools' skills on this PC, never edited | 126 skills |
