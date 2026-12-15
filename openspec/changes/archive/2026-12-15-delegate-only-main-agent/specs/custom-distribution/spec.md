## MODIFIED Requirements

### Requirement: Deploying page and instruction changes
`Deploy-HermesCustom.ps1` SHALL copy the default profile's and the researcher's SOUL.md and the Projects Hub desktop page into the Hermes home, keeping a timestamped backup of each replaced file, and SHALL skip unchanged files.

#### Scenario: Page edited
- **WHEN** `plugins/projects-hub/desktop/plugin.js` is edited and the deploy script is run
- **THEN** the desktop copy is replaced, the old one is in `backups`, and pressing Ctrl+R in Hermes shows the change
