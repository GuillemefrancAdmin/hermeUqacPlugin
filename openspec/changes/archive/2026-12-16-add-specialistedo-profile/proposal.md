## Why

The DO specialist agent (`specialistedo` profile, skill `redaction-do-da`) was built by the Kanban card of the `agentSpecialisteDo` project and lives only on this PC: its skill in the project folder, its persona copied by hand into the profile, its profile cloned from `default`. The owner wants it in hermeUqacPlugin so the installer sets it up on another PC and its instructions follow the repository's rules.

## What Changes

- `skills/redaction-do-da/`: the skill (SKILL.md, references, `controleClassement.py`) moves here; the repository becomes its source. The profile links to it, like `project-kickoff`. The copy in the project folder is removed (a pointer stays in its README).
- `profiles/specialistedo/`: `SOUL.md` (the persona, with the questions-with-choices rule), role-only `config.yaml` (toolsets, Kanban limits; no model, no keys), `distribution.yaml`.
- `scripts/Install-HermesCustom.ps1`: installs the profile, links `redaction-do-da` and `project-kickoff` into it, links its SourceBook notebooks folder to the default profile's, seeds bundled skills, and warns when the knowledge base folder (`<ProjectsRoot>\agentSpecialisteDo`) is missing.
- `scripts/Deploy-HermesCustom.ps1`: copies `profiles/specialistedo/SOUL.md` into the profile.
- The knowledge base (`gabarits/`, `baseConnaissance/`, …) stays in the project folder, out of the repository: it may hold organisation documents.

## Capabilities

### New Capabilities

- `do-specialist-agent`: the DO/DA specialist profile and skill.

### Modified Capabilities

- `custom-distribution`: the installer and deploy handle the specialist profile.

## Impact

- On this PC: the live profile switches from `skills.external_dirs` (project folder) to a link to the repository; its model setting (Claude Opus on Anthropic) is kept, since models stay per user.
- On another PC: the agent needs the `agentSpecialisteDo` project folder (knowledge base) and the SourceBook notebook `nb_1b92750753`; the skill reads the knowledge base by absolute path.
