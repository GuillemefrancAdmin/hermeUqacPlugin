# Spec Delta

## ADDED Requirements

### Requirement: Optional video renderer
`/uqac init video` SHALL offer to install the renderer of the phase videos, and SHALL install it only after the user approves. Plain `/uqac init` SHALL NOT list it, ask about it or count it as pending. The renderer SHALL go in the plugin's own data folder, at a fixed version, without changing the computer's global packages.

#### Scenario: Plain setup unchanged
- **WHEN** the user types `/uqac init` on a computer without the renderer
- **THEN** the items, their order and the number of questions are the same as before this change

#### Scenario: Renderer asked for
- **WHEN** the user types `/uqac init video` and approves
- **THEN** the renderer is installed in the plugin's data folder, tried once, and the answer says that phase videos can be made

#### Scenario: Node.js or FFmpeg missing
- **WHEN** Node.js 22.19 or later, or FFmpeg, is missing
- **THEN** nothing is installed, and the answer names what is missing and how to get it
