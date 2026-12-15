# runtime-environment Specification

## Purpose
The machine and services this setup runs on and depends on, so a coding agent knows what is available, what is local to this PC, and what each other user must bring.

## Requirements

### Requirement: Platform
The setup SHALL run on Windows 11 with Hermes Agent from the Microsoft Store (Nous Research), Hermes home `%LOCALAPPDATA%\hermes`, two profiles (`default` and `researcher`), git, Python on PATH, and PowerShell 5.1. Scripts SHALL work in Windows PowerShell 5.1 (no `??`, `?:`, `&&` or `||`) and use absolute paths.

#### Scenario: Writing a script
- **WHEN** an agent adds a PowerShell script to `scripts/`
- **THEN** it parses and runs in Windows PowerShell 5.1

### Requirement: Language model
Agents SHALL run on a local model (a Qwen model, `qwen4-35b-a3b-compact` at the time of writing) served through the user's own LiteLLM proxy as an OpenAI-compatible custom provider. Each other user SHALL configure their own provider with `hermes model`; no model or key is part of this repository. Agent instructions SHALL be written for a small local model: short steps, fixed limits, one call per expensive tool, explicit stop conditions.

#### Scenario: Instructions with an open-ended loop
- **WHEN** a skill says « search until you have enough »
- **THEN** it is rewritten with a fixed number of searches and a stop rule

### Requirement: Context window matches the model server
The `context_length` set for the model in each profile (`custom_providers` → provider → `models` → model) SHALL NOT exceed the window the model server advertises (131,072 tokens for the current Qwen model). Hermes compresses a conversation only as it nears that value, so a larger pin lets long Kanban runs overflow the real window. Each user sets it for their own provider.

#### Scenario: Pin larger than the server's window
- **WHEN** `errors.log` warns « model.context_length pins … but the provider advertises … »
- **THEN** the pin is lowered to the advertised value in both profiles and the gateway is restarted

#### Scenario: Cards crash with « Repetition Detected »
- **WHEN** Kanban runs end with « Response Stopped — Repetition Detected » and cards are blocked after 2 failures
- **THEN** the context pin is checked first, then the blocked cards are unblocked once it is fixed

### Requirement: Sampling settings for the local model
Each profile's custom provider for the Qwen model SHALL send Qwen's recommended thinking-mode sampling through `extra_body`: `temperature: 0.6`, `top_p: 0.95`, `presence_penalty: 1.5`. Without them the model server's defaults apply and long Kanban runs fall into repetition loops. Each user adds them to their own provider entry.

#### Scenario: Reasoning loops on long runs
- **WHEN** `errors.log` shows « Stream cut: the reasoning turned into a runaway repetition loop » with the context pin already correct
- **THEN** the provider's `extra_body` is checked with `hermes -p <profile> config get custom_providers` and the three values are added if missing

### Requirement: Research and voice services
Research SHALL use the SourceBook plugin (notebooks, deep research, studio audio), which relies on the user's SearXNG search, Keenable page fetching and Hermes text-to-speech. These services are the user's own and SHALL be optional for other users: skills SHALL have a fallback (`web_search` + `web_extract`) and SHALL report when a service is missing instead of failing silently.

#### Scenario: SourceBook missing
- **WHEN** SourceBook tools are not available
- **THEN** the analysis uses the web fallback with its limits and says so in ANALYSIS.md

### Requirement: Kanban workers
Background work SHALL run as Hermes Kanban workers: a card in Prête with an assignee (`default` or `researcher`) is picked up by the dispatcher; a card blocked twice may be split into sub-cards by Hermes's decomposer. Cards needing physical work (bench measurements, photos) SHALL block and ask the user for the data, never produce numbers.

#### Scenario: Card needs measurements
- **WHEN** a worker gets a card that asks for laboratory measurements
- **THEN** it comments the request for data and blocks the card

### Requirement: Remote access network
Remote access SHALL go through Tailscale (`tailscale serve` for HTTPS inside the tailnet). The same machine also serves the LiteLLM proxy to the tailnet; agents SHALL NOT change existing `tailscale serve` routes other than Hermes's own.

#### Scenario: Adding an HTTPS route
- **WHEN** a new service needs HTTPS on the tailnet
- **THEN** it gets a new port, and the routes for LiteLLM and Hermes stay unchanged
