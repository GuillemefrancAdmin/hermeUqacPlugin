## ADDED Requirements

### Requirement: Answers watch installed
The deploy SHALL copy `skills/redaction-do-da/scripts/surveillerReponses.py` to the `scripts\` folder of the specialist profile. The installer SHALL create the scheduled job « surveiller-reponses-do » (every 30 minutes, monitor script, skill `redaction-do-da`, result kept locally) when the profile has no job of that name.

#### Scenario: Install run twice
- **WHEN** the installer runs on a PC where the job already exists
- **THEN** it keeps the job and does not create a second one
