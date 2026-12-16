# custom-distribution Specification

## Purpose
How this repository is applied to a Hermes installation, on this PC or another one: what is linked, copied or installed, what is never shared, and how upstream updates are taken. Implemented by `scripts/Install-HermesCustom.ps1`, `scripts/Deploy-HermesCustom.ps1`, `pack/` and `.gitignore`.

## Requirements

### Requirement: One-command install
On a PC with Hermes (started once), git and Python, `Install-HermesCustom.ps1` SHALL install the unmodified plugins from `pack/hermes-pack.yaml`, link and enable every plugin folder under `plugins/`, link the repository's skills into the default and researcher profiles, install the researcher profile distribution if missing, apply `settings/config-set.txt`, and run the deploy script. It SHALL end by listing the manual steps (models, gateway restart, enabling plugins in the app).

#### Scenario: Fresh PC
- **WHEN** the user clones the repository and runs the installer with `-ProjectsRoot`
- **THEN** Projects Hub, SourceBook, the kickoff and idea-workflow skills, the hub skills, the researcher profile and the settings are in place, and the user is told to choose models

### Requirement: Hub skills reinstalled by identifier
The installer SHALL install each skill of `skills/hub-skills.txt` into the profiles listed on its line (`researcher` meaning the installer's researcher profile), with `hermes -p <profile> skills install <identifier> --yes`, skipping skills that profile's hub record already lists. `-SkipHubSkills` SHALL skip this step.

#### Scenario: Skill already installed
- **WHEN** the default profile's `.hub\lock.json` already lists `official/research/llm-wiki`
- **THEN** the installer reports it as already installed and does not reinstall it

### Requirement: Modified bundled skills on a new profile
Hermes copies its bundled skills into a profile only when the profile first starts. Before the deploy, the installer SHALL seed them with `hermes -p <profile> skills opt-in --sync` in each profile that lacks `skills\research\grounded-citations`, unless the profile opted out (`.no-bundled-skills`). The deploy script SHALL still skip a destination whose folder is missing.

#### Scenario: Researcher profile just installed
- **WHEN** the installer creates the researcher profile
- **THEN** it seeds the bundled skills, the deploy copies the grounded-citations fix, and `hermes -p <profile> skills list-modified` lists grounded-citations

#### Scenario: Profile opted out of bundled skills
- **WHEN** a profile has a `.no-bundled-skills` marker
- **THEN** the installer does not seed it and the deploy skips grounded-citations there

### Requirement: Safe to run again
The installer SHALL check each step: existing correct links are kept, an existing researcher profile is kept, and a folder that would be replaced by a link is first moved aside with a timestamp.

#### Scenario: Second run
- **WHEN** the installer is run twice
- **THEN** the second run changes nothing and reports each item as already in place

### Requirement: Projects root
The installer SHALL ask for the projects folder when it is not given (default `D:\Github\hermesProject`) and, when it differs from the default, SHALL write it into the user's copy of the kickoff skill.

#### Scenario: Other drive
- **WHEN** the installer is given `-ProjectsRoot "C:\Projets"`
- **THEN** new projects are created under `C:\Projets`

### Requirement: Customised plugins as full source
Each customised plugin SHALL live in `plugins/<name>` as its complete source with the author's history (added with `git subtree add`). Author updates SHALL be taken with `git subtree pull`, and unmodified plugins SHALL be listed in `pack/hermes-pack.yaml` pinned to exact commits.

#### Scenario: New author version
- **WHEN** the author of Projects Hub publishes a new version
- **THEN** `git subtree pull --prefix=plugins/projects-hub <author repo> main` merges it with the local changes, and conflicts are resolved in this repository

### Requirement: Nothing private is shared
The repository SHALL NOT contain keys, tokens, passwords, password hashes, `.env`, `auth.json`, databases, chats, memories, project data, or files generated with local machine details. The model provider, web search, voice, Tailscale and web sign-in SHALL stay each user's own.

#### Scenario: Before a push
- **WHEN** changes are committed
- **THEN** `.gitignore` excludes secret and generated files, and a scan of tracked files finds no secrets

### Requirement: Deploying page and instruction changes
`Deploy-HermesCustom.ps1` SHALL copy the default profile's and the researcher's SOUL.md and the Projects Hub desktop page into the Hermes home, keeping a timestamped backup of each replaced file, and SHALL skip unchanged files.

#### Scenario: Page edited
- **WHEN** `plugins/projects-hub/desktop/plugin.js` is edited and the deploy script is run
- **THEN** the desktop copy is replaced, the old one is in `backups`, and pressing Ctrl+R in Hermes shows the change

### Requirement: Modified bundled skills deployed whole
For a skill shipped with Hermes and modified in this repository (`grounded-citations`), the deploy SHALL copy every file of `skills/<name>/` into each profile's copy, not only `SKILL.md`, because Hermes never updates a user-modified skill folder. The replaced files SHALL be backed up first. When Hermes ships a new version of the skill, `skills/<name>/` SHALL be updated with a stock commit, then the local change reapplied in a second commit.

#### Scenario: New scripts in a Hermes release
- **WHEN** the Hermes release adds scripts to the skill and the repository copy is updated
- **THEN** the next deploy puts those scripts in the default and researcher profiles, and `hermes skills list-modified` still lists the skill

### Requirement: Specialist profile installed
The installer SHALL install the `specialistedo` profile from `profiles/specialistedo` when it does not exist, link `redaction-do-da` and `project-kickoff` into it, link its `plugin-data\sourcebook\notebooks` folder to the default profile's notebooks folder when absent, and seed its bundled skills. The deploy SHALL copy `profiles/specialistedo/SOUL.md` into the profile.

#### Scenario: Install on a new PC
- **WHEN** the installer runs on a PC without the `specialistedo` profile
- **THEN** the profile exists afterwards with the linked skill, SourceBook access to the default notebooks, and the repository's SOUL.md

### Requirement: Answers watch installed
The deploy SHALL copy `skills/redaction-do-da/scripts/surveillerReponses.py` to the `scripts\` folder of the specialist profile. The installer SHALL create the scheduled job « surveiller-reponses-do » (every 30 minutes, monitor script, skill `redaction-do-da`, result kept locally) when the profile has no job of that name.

#### Scenario: Install run twice
- **WHEN** the installer runs on a PC where the job already exists
- **THEN** it keeps the job and does not create a second one
