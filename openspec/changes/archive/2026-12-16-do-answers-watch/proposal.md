## Why

The owner answers the DO collection questions in the Projects Hub « Questions » tab. Nothing then tells the DO specialist that the answers are complete, so the next DO version waits until the owner asks for it.

## What Changes

- New script `skills/redaction-do-da/scripts/surveillerReponses.py` (stdlib): scans the projects folder for DO/DA projects whose latest `*QuestionsCollecte*V<n>.md` has every question answered in `0Commun/correspondance/*ReponsesCollecte{Do,Da}.md`, with answers newer than the latest draft in `<phase>/brouillons/`. Prints one stable « PRET | … » line per such project, nothing otherwise.
- Scheduled job « surveiller-reponses-do » on the `specialistedo` profile, every 30 minutes, in Hermes monitor mode: the script runs first and the agent runs only when its output changes. The agent then integrates the answers (skill steps 4 to 6, unattended: no questions asked), writes the next DO version, checklist and, if needed, SIGRI form, and new questions in the next questions file.
- Deploy copies the script to the profile's `scripts\` folder (Hermes runs only scripts from there). The installer creates the job when the profile has none of that name.
- Result kept with the job (`deliver local`); the produced files and the project register show the work.

## Capabilities

### New Capabilities

### Modified Capabilities

- `do-specialist-agent`: answers watch.
- `custom-distribution`: deploy copies the watch script; installer creates the job.

## Impact

- No model call while nothing changes; one agent run (Claude Opus on this PC) each time a project's answers become complete, and one short « Rien à faire » run when its line disappears.
- Projects folder: `HERMES_PROJECTS_ROOT`, default `D:\Github\hermesProject`.
