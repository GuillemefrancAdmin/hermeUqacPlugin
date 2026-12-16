## 1. Kickoff skill

- [x] 1.1 `skills/project-kickoff/SKILL.md`: step A0 « Cadrage » with grill-me and limits; replace « do not ask questions »; Cadrage into A6 and A8; part B step 1 uses it; fix front matter
- [x] 1.2 `templates/AGENTS.md`: « Cadrage » section
- [x] 1.3 `scripts/delegate_analysis.py`: optional `--brief`

## 2. Main agent

- [x] 2.1 `profiles/default/SOUL.md`: exception to the one-question rule for the Cadrage

## 3. Specs, deploy, verify

- [x] 3.1 Delta specs; `openspec validate kickoff-grill-me --strict`
- [x] 3.2 Python syntax check; run `Deploy-HermesCustom.ps1`; live SOUL.md matches; `hermes skills list` shows project-kickoff and grill-me
- [x] 3.3 Commit, secret scan, push; archive the change
