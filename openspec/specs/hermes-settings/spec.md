# hermes-settings Specification

## Purpose
Shared Hermes settings that let the local model finish long tasks (SourceBook research and audio, compression, Kanban helpers) and keep background work to one card at a time. Defined in `settings/config-set.txt` and applied by the installer.

## Requirements

### Requirement: Long timeouts for helper tasks
Every helper (auxiliary) task used by the setup SHALL have a 600-second timeout instead of Hermes's 30-second default: compression, title_generation, session_search, web_extract, background_review, curator, vision, goal_judge, kanban_decomposer, triage_specifier, side_question, sourcebook_studio, sourcebook_audio, sourcebook_chat, sourcebook_ingest.

#### Scenario: Audio briefing generation
- **WHEN** SourceBook's studio takes several minutes to write and voice a briefing
- **THEN** the call is not cut after 30 seconds

### Requirement: Long tool call limits
Tool calls SHALL be allowed 1800 seconds, both sequential calls and concurrent batches.

#### Scenario: Slow research tool
- **WHEN** a deep research tool call runs for 20 minutes
- **THEN** Hermes does not stop it for exceeding the tool time limit

### Requirement: Kanban pacing
Both profiles SHALL set `kanban.max_in_progress: 1` and `kanban.review_dispatch: true`. Open question: on 2026-12-15, 2 cards ran at the same time on each of 2 boards with this setting, so the limit may apply per board or per profile; this is not yet verified.

#### Scenario: Settings applied
- **WHEN** the installer has run
- **THEN** `hermes -p <profile> config get kanban.max_in_progress` returns 1 for the default and researcher profiles

### Requirement: Same settings in both profiles
The settings SHALL be applied to both the default and the researcher profile, from the single list in `settings/config-set.txt`.

#### Scenario: Changing a timeout
- **WHEN** a timeout is changed in `settings/config-set.txt` and the installer is run
- **THEN** both profiles get the new value
