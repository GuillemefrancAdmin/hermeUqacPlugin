## Why

Hermes on this PC moved to v1.0.5, whose bundled `grounded-citations` skill gained citation provenance and report scripts (`citation_ledger.py`, `citation_provenance.py`, `citation_reports.py`, `references/report-provenance.md`). Our modified copy was still the v1.0.2 one, and Hermes never updates a user-modified skill, scripts included, so the installed profiles kept the old scripts.

## What Changes

- `skills/grounded-citations/`: stock v1.0.5 files (one commit), then the local fix reapplied (script path through `HERMES_HOME`).
- `scripts/Deploy-HermesCustom.ps1`: copies every file of `skills/grounded-citations/` into both profiles, not only `SKILL.md`, with a backup of each replaced file.
- `repository-layout` reference updated to say every file is copied.

## Capabilities

### New Capabilities

### Modified Capabilities

- `custom-distribution`: modified bundled skills are deployed whole.

## Impact

- Both profiles' `grounded-citations` get the v1.0.5 scripts on the next deploy. The ledger format may differ from v1.0.2; the skill handles its own ledger.
