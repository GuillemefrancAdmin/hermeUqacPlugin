# ai-testing Specification

## Purpose
An AI agent can test the plugin on its own, without a person at the screen and without risk for the user's Hermes: automatic checks, an MCP server and an HTTP API, all over the same throwaway Hermes (`testing/`, documented in `docs/TESTING.md`).

## Requirements

### Requirement: Throwaway Hermes
The harness SHALL load the plugin from the working tree into an empty Hermes home in the temp folder, through the plugin's own `register(ctx)` and dashboard router, with Hermes's real projects and kanban code. It SHALL delete that home when it ends.

#### Scenario: Reset after a code change
- **WHEN** the plugin's code was edited and `reset` is called
- **THEN** the sandbox is empty again and runs the edited code

### Requirement: Nothing outside the sandbox
The harness SHALL refuse, and record, any write outside its folder, any program start and any network access by the plugin. The dialogs, the voice, SourceBook, the opening of files, the video renderer and ComfyUI SHALL be simulated.

#### Scenario: The plugin starts a program
- **WHEN** the plugin tries to restart Hermes Desktop or to install a plugin
- **THEN** no program is started, the plugin reports a failure and the attempt is listed

#### Scenario: A phase video is rendered
- **WHEN** a check renders the video of a finished phase
- **THEN** the simulated renderer writes a small stand-in file in the sandbox, and no program or network is used

### Requirement: Checks
`python testing/launch.py check` SHALL run every check, each in an empty sandbox, and exit with 0 only when all pass. `--json` SHALL give the report as JSON, and names SHALL limit the run to these checks.

#### Scenario: A check fails
- **WHEN** the plugin no longer does what a check expects
- **THEN** the exit code is 1 and the report gives the expectation and the plugin's answer

### Requirement: MCP server and HTTP API
`launch.py mcp` SHALL serve the harness over MCP on stdin and stdout, and `launch.py serve` over HTTP on 127.0.0.1. Both SHALL let a client call the plugin's tools, `/uqac` commands and dashboard routes, read and write the sandbox's files, answer the dialogs, reset the sandbox and run the checks. The HTTP API SHALL refuse requests for another host or from another origin.

#### Scenario: A web page calls the HTTP API
- **WHEN** a page of another site sends a request to the API
- **THEN** the API answers 403 and does nothing
