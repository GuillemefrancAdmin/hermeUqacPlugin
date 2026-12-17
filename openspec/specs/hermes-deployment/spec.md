# hermes-deployment Specification

## Purpose
How changes from this repository reach the running Hermes Agent, how the gateway is restarted safely, how remote clients connect, and how to check that a deployment worked. Any coding agent that changes a skill, plugin, profile or setting must follow it.

## Requirements

### Requirement: What each change needs to take effect
After a change, the step listed for that kind of file in « Steps per changed file » (Reference) SHALL be done before the change is reported as live.
#### Scenario: Page and route changed together
- **WHEN** both `plugin.js` and `plugin_api.py` of Projects Hub changed
- **THEN** the deploy script is run, the gateway is restarted, and the user is asked to press Ctrl+R

### Requirement: Restart the gateway without breaking work
Before restarting, the agent SHALL check running Kanban cards (`hermes kanban boards list`, look for `running=`) and SHALL restart with `hermes -p default gateway restart` without `--yes`, which refuses while sessions are live. `--yes`, which interrupts running cards and chats, SHALL be used only when the user explicitly asks to restart now.

#### Scenario: Cards are running
- **WHEN** a restart is needed and cards are running
- **THEN** the agent waits for them to finish (or asks the user), instead of interrupting them

#### Scenario: User says restart now
- **WHEN** the user says « restart it now »
- **THEN** the agent runs the restart with `--yes` and reports which cards were interrupted

### Requirement: Recover cards after an interrupted restart
After a restart that interrupted cards, cards left blocked only because of the interruption (last run exit code 130, « interrupted ») SHALL be unblocked so they return to Prête. Cards blocked for another reason SHALL stay blocked.

#### Scenario: Interrupted research card
- **WHEN** `hermes kanban show <id>` shows the last run ended with exit code 130 « interrupted »
- **THEN** the agent runs `hermes kanban --board <board> unblock <id>` and tells the user
### Requirement: Check a deployment
After a gateway restart, the agent SHALL check that `http://127.0.0.1:9120/api/status` answers 200 (503 for about 20 seconds while starting), that `%LOCALAPPDATA%\hermes\logs\agent.log` has a new `Mounted plugin API routes: /api/plugins/<plugin>` line for each changed plugin, and that `logs\errors.log` has no new error for it. Projects Hub's « No `__init__.py` » warning is expected.

#### Scenario: Plugin failed to load
- **WHEN** no new « Mounted plugin API routes » line appears for the plugin
- **THEN** the agent reads `errors.log`, fixes the cause, and does not report the change as live

### Requirement: HTTP checks from PowerShell
HTTP checks from PowerShell SHALL use `curl.exe --noproxy '*'`, because `Invoke-WebRequest` gives false 503 errors on this machine.

#### Scenario: Checking the web app
- **WHEN** the agent checks that the web app answers
- **THEN** it runs `curl.exe -s --noproxy '*' -o NUL -w '%{http_code}' <url>`
### Requirement: Remote access over Tailscale only
The Hermes web app SHALL be reachable only inside the user's Tailscale network: `webapp.enabled: true`, bound to the machine's Tailscale address on port 9120 (plus loopback), published over HTTPS with `tailscale serve --https=8443` to `http://127.0.0.1:9120`. Sign-in is the web app password the user sets with `hermes webapp password --username <name>`. An agent SHALL NOT choose, type or store that password, and firewall changes are run by the user.

#### Scenario: Remote PC connects
- **WHEN** a second PC on the same tailnet opens `https://<machine>.<tailnet>.ts.net:8443`
- **THEN** it gets the Hermes sign-in page, and the API answers 401 without a session cookie

### Requirement: Remote desktop clients
A Hermes desktop app on another PC SHALL be connected to this gateway's address, and SHALL have its own copy of each desktop plugin page (`%LOCALAPPDATA%\hermes\desktop-plugins\<name>\plugin.js`), because the desktop app loads plugin pages from its own disk. Plugins SHALL be turned on in each client (Settings > Plugins); those choices are stored per client.

#### Scenario: Remote PC lacks the projects page
- **WHEN** the remote desktop app shows no Projects or Kanban pages
- **THEN** the plugin pages are copied to that PC and the plugins are turned on in its Settings > Plugins

### Requirement: Hermes app updates
After a Hermes app update (the Store updates it automatically), the agent SHALL check that the links and plugins still load (`hermes skills list`, `hermes plugins list`) and SHALL update the Hermes source path in `hermeUqacPlugin.code-workspace` to the new version folder.

#### Scenario: Version folder changed
- **WHEN** the WindowsApps folder name has a new version number
- **THEN** the workspace's read-only Hermes source folder is pointed at it

## Reference

### Steps per changed file

| Changed | Step needed |
|---|---|
| `skills/**` | Nothing (linked; used from the next agent turn) |
| `plugins/<name>/desktop/plugin.js` | `scripts\Deploy-HermesCustom.ps1`, then Ctrl+R in the Hermes app |
| `plugins/<name>/dashboard/*.py` (server routes) | Gateway restart |
| `plugins/<name>` agent code (`__init__.py`, tools) | Gateway restart |
| `profiles/default/SOUL.md` | `scripts\Deploy-HermesCustom.ps1` (used from the next new chat session, `/new`) |
| `profiles/researcher/SOUL.md` | `scripts\Deploy-HermesCustom.ps1` (used from the researcher's next run) |
| `settings/config-set.txt` | `scripts\Install-HermesCustom.ps1 -SkipPlugins` (applies to both profiles), then gateway restart |
