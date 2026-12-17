# Tasks

## 1. Validate the change artifacts

- [x] 1.1 Run `openspec validate add-uqac-plugin-github-update --strict` and verify the change passes validation (proposal, delta spec, design, tasks all present and schema-compliant)
- [x] 1.2 Confirm the delta spec path is `specs/uqac-project-management/spec.md` (matches the existing capability path from `openspec list --specs`) and verify no other capability path was invented

## 2. Commit the documentation change

- [ ] 2.1 Commit only the change artifacts (`openspec/changes/add-uqac-plugin-github-update/proposal.md`, `specs/uqac-project-management/spec.md`, `design.md`, `tasks.md`) with a message describing the update path refinement, and verify no secrets are present in the diff
- [ ] 2.2 Push to `origin main` and verify the push succeeds

## Workflow follow-up

- Archive the change after validation and commit are satisfied.
- Verify the archived result.