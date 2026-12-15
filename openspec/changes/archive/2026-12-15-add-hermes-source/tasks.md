## 1. Add the source

- [x] 1.1 `git subtree add --prefix=hermes-agent https://github.com/NousResearch/hermes-agent.git v1.0.2` (full history)
- [x] 1.2 Check `hermes-agent/` matches the installed checkout at the same tag (same HEAD tree)

## 2. Docs

- [x] 2.1 `README.md`: add `hermes-agent/` to the folder table; reword the « never edit the installed Hermes source » rule
- [x] 2.2 `AGENTS.md`: « What this project is », « How to make a change », hard rules and useful commands mention `hermes-agent/`
- [x] 2.3 `openspec/config.yaml` context: the repository now includes the Hermes source copy
- [x] 2.4 `openspec validate add-hermes-source --strict`

## 3. Finish

- [x] 3.1 Commit docs and change; push to `origin main` (large first push)
- [x] 3.2 Archive the change so `openspec/specs` is updated
