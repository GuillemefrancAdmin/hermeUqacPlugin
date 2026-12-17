## 1. Plugin

- [x] 1.1 `plugin.yaml`, `dashboard/manifest.json`, `README.md` for `plugins/uqac-project-management`
- [x] 1.2 Routes in `dashboard/plugin_api.py`: `GET /projects`, `GET /workspace/{id}/cadrage`, `POST /workspace/{id}/cadrage/answer`, `POST /workspace/{id}/cadrage/round`, with the grill-rule checks

## 2. Spec and syntax

- [x] 2.1 Update `openspec/specs/repository-layout` Reference with the plugin folder and its link
- [x] 2.2 Syntax check (Python `ast.parse`) and a functional test of the parse/answer functions against a synthetic questions file

## 3. Deploy and verify

- [x] 3.1 Folder link into the Hermes home; `hermes plugins enable uqac-project-management`
- [x] 3.2 Gateway restart when no Kanban card is running; check `agent.log` mount line, `errors.log`, and `curl.exe` status

## 4. Finish

- [x] 4.1 `openspec validate --specs --strict`; commit only this change's files; secret scan; push `origin main`; archive the change