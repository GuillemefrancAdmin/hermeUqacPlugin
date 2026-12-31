# Spec Delta

## ADDED Requirements

### Requirement: The video of a phase
A finished phase's view SHALL have a « Vidéo de présentation » section with its latest version, length and date, and « Regarder », which opens it in Windows's video player. It SHALL show the state of a rendering under way, the reason of a failure, and « Pas à jour » for an out-of-date video. A phase that is not finished SHALL NOT show the section.

#### Scenario: Watching the video
- **WHEN** the user clicks « Regarder » on finished phase 1
- **THEN** the latest version of its video opens in Windows's video player

#### Scenario: Rendering under way
- **WHEN** the video of phase 2 is being rendered
- **THEN** the section shows the current stage and updates by itself until it is done or failed

### Requirement: Asking for a phase's video from the page
A finished phase SHALL offer « Créer la vidéo », or « Refaire la vidéo » when it has one. The page SHALL open the agent's chat with the request; it SHALL NOT write the scenario or start the rendering itself. Without the renderer, it SHALL show `/uqac init video` instead.

#### Scenario: First video asked from the page
- **WHEN** the user clicks « Créer la vidéo » on finished phase 1
- **THEN** the agent's chat opens on this project with the request, and the agent prepares the scenario to approve

#### Scenario: Renderer not installed
- **WHEN** the renderer is not installed
- **THEN** the section says that `/uqac init video` adds it, and has no « Créer la vidéo »
