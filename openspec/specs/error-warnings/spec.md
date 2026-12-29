# error-warnings Specification

## Purpose
The user learns of every error the plugin meets, including those it can work around.

## Requirements
### Requirement: No silent error
When the plugin meets an error and goes on (an unreadable file, database, board, notebook or Word document, a Hermes command that fails, data it leaves out), it SHALL write it in Hermes's log and tell the user, in French, what failed. A file that does not exist yet SHALL NOT count as an error.

#### Scenario: Error during a tool or a command
- **WHEN** `uqac_project`, `uqac_setup` or `/uqac` works around an error
- **THEN** its answer ends with one « ⚠ » line per error

#### Scenario: Unexpected error
- **WHEN** an error that the code does not expect stops a tool or a command
- **THEN** the answer is « ✗ Erreur imprévue du plugin UQAC » with the error, and the details are in Hermes's log

### Requirement: Warnings on the page
The page's project, phase, installation, questions and deletion routes SHALL return « warnings », and the page SHALL show them in a « problème à signaler » box on the home, in a project and in « 0 · Installation » for as long as the error lasts.

#### Scenario: Unreadable deliverable
- **WHEN** the latest Word deliverable of a project cannot be read
- **THEN** the project's view names the document and says that its figures are missing

#### Scenario: Project folder moved
- **WHEN** the folder of a project made by the plugin no longer exists
- **THEN** the home says which project and which folder, instead of only leaving the project out

### Requirement: The agent passes warnings on
The uqac agent SHALL tell the user of every « ⚠ » and « ✗ » line of a tool's answer, in plain French, with what to do.

#### Scenario: A document SourceBook cannot read
- **WHEN** a tool's answer has a « ⚠ Not read » line
- **THEN** the agent names the document and the reason to the user before going on
