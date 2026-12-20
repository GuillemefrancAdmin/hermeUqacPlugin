# Workflow

## 1. User flow: `/uqac init` to Cadrage

Simplified BPMN view (User and Hermes system lanes), editable in draw.io: [diagrams/1. uqac-setup.drawio](diagrams/1.%20uqac-setup.drawio).

```mermaid
flowchart TD
    A["User types /uqac init<br/>(local chat only)"] --> B{"Messaging chat?<br/>(Telegram, Discord…)"}
    B -- Yes --> B1["Refused"]
    B -- No --> C["Command returns at once<br/>and starts an agent turn"]
    C --> D["UQAC plugin turned on in every agent<br/>(no question asked)"]
    D --> E["Build pending list, fixed order:<br/>1. bundled agents (agents/) missing or outdated<br/>2. required plugins missing or off in any agent"]
    E --> F{"Anything pending?"}
    F -- No --> R
    F -- Yes --> G["Agent asks Yes / No with clarify buttons<br/>(max 5 questions per form)"]
    G --> H["Agent calls uqac_setup tool<br/>with the items answered Yes"]
    H --> I["Tool installs only approved + still-pending UQAC items"]
    I --> I1["Agent: install/update from agents/,<br/>copy model/provider/key, file under 'uqac'"]
    I --> I2["Plugin: install with Python packages,<br/>turn on in every agent"]
    I1 --> R
    I2 --> R
    R{"Agent asks: restart Hermes Desktop?"}
    R -- No --> Z["Done (panes stay off)"]
    R -- Yes --> S["desktop_panes/restart.cjs:<br/>close app → turn on panes of kanban-empowered,<br/>memory-wiki, sourcebook and UQAC Projets → reopen"]
    S --> T["User opens a chat with the uqac agent"]
    Z --> T
    T --> U["User asks the agent for<br/>a project's Cadrage"]
    U --> V["Grill rounds (grill-me skill):<br/>French questions, each with<br/>a recommended answer"]
    V --> W{"All fixed points clear?"}
    W -- No --> V
    W -- Yes --> X["Cadrage complete<br/>(state via /api/plugins/uqac-project-management/)"]

    G -. "fallback" .-> G2["/uqac init text →<br/>/uqac init yes | no"]
    G2 --> I
```

## 2. Dev loop: change, reset, retest, spec, commit

```mermaid
flowchart LR
    A["Change code<br/>(uqac_agent.py, agents/, desktop_panes/)"] --> B["scripts/reset-hermes.ps1<br/>(fresh Hermes, keeps model setup,<br/>backs up chats, clears pane choices)"]
    B --> C["Install/update plugin"]
    C --> D["Run /uqac init from scratch<br/>in Hermes Desktop"]
    D --> E{"Works end to end?<br/>(buttons, installs, restart, panes)"}
    E -- No --> A
    E -- Yes --> F["Update OpenSpec<br/>(openspec/specs/*)"]
    F --> G["Update README"]
    G --> H["Commit on main"]
```

## 3. LGGRI project process (to build)

The process the `uqac` agent will guide, from [referencedocument/UQAC/LGGRI/agent_lggri_projet_hermes.md](../referencedocument/UQAC/LGGRI/agent_lggri_projet_hermes.md): [diagrams/lggri-workflow.drawio](diagrams/lggri-workflow.drawio). Open it in VS Code with the Draw.io Integration extension (`hediet.vscode-drawio`, recommended in `.vscode/extensions.json`).
