# Spec Delta

## MODIFIED Requirements

### Requirement: Nothing outside the sandbox
The harness SHALL refuse, and record, any write outside its folder, any program start and any network access by the plugin. The dialogs, the voice, SourceBook, the opening of files, the video renderer and ComfyUI SHALL be simulated.

#### Scenario: The plugin starts a program
- **WHEN** the plugin tries to restart Hermes Desktop or to install a plugin
- **THEN** no program is started, the plugin reports a failure and the attempt is listed

#### Scenario: A phase video is rendered
- **WHEN** a check renders the video of a finished phase
- **THEN** the simulated renderer writes a small stand-in file in the sandbox, and no program or network is used
