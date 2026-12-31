# phase-video Specification

## Purpose
Gives the client and UQAC management a 2 to 3 minute French video of each finished phase of a project, made only from the documents of that phase and approved by the user before it is rendered.

## Requirements

### Requirement: One video per finished phase
The plugin SHALL make a presentation video for one phase at a time, and only for a phase whose steps are all done and whose summary exists. Otherwise it SHALL refuse, say what is missing, and write nothing.

#### Scenario: Phase still under way
- **WHEN** a video is asked for phase 2 while one of its steps is not done
- **THEN** the answer starts with ✗, says that phase 2 is not finished, and no file is written

#### Scenario: Phase 5 with several milestones
- **WHEN** the first of three milestones of phase 5 is approved
- **THEN** no video is offered, because the steps of the other milestones are not done

### Requirement: The video is offered, never imposed
Once a phase is summed up, the agent SHALL ask one question: make the video now, later, or not for this phase. The answer SHALL be recorded with the phase. `start_phase` SHALL NOT depend on the video.

#### Scenario: The user postpones
- **WHEN** the user answers « Plus tard » at the end of phase 1
- **THEN** phase 2 starts normally, and the video of phase 1 can still be asked for from the page or in the chat

#### Scenario: The user refuses
- **WHEN** the user answers « Pas pour cette phase »
- **THEN** the agent does not offer it again when the project is resumed

#### Scenario: Renderer not installed
- **WHEN** a phase is summed up and the video renderer is not installed
- **THEN** the agent says once that `/uqac init video` adds it, installs nothing, and goes on

### Requirement: Only the documents of the phase
The scenario SHALL use only files inside that phase's folder, plus the project's name. Each scene SHALL name the files it comes from. The plugin SHALL refuse a scenario that names a file outside the phase's folder or one that does not exist.

#### Scenario: Source from another phase
- **WHEN** a scene of the phase 3 video names a file of `2-dossier-opportunite`
- **THEN** the scenario is refused, the scene and the file are named, and nothing is rendered

#### Scenario: Several versions of the deliverable
- **WHEN** the phase holds V1 and V2 of its deliverable
- **THEN** the brief given to the agent lists V2 and leaves V1 out

### Requirement: Figures come from the sources
Every number on screen or in the narration SHALL be found in the text of a file its scene names. The plugin SHALL refuse a scenario with a number it does not find, naming the scene and the number.

#### Scenario: Invented amount
- **WHEN** a scene shows « 48 000 $ » and none of its sources holds that amount
- **THEN** the scenario is refused with that scene and « 48 000 »

#### Scenario: Same amount written differently
- **WHEN** a scene shows « 48 000 $ » and its source holds « 48000,00 $ »
- **THEN** the number is accepted

### Requirement: Unknown values stay unknown
A value the documents mark « À préciser », « déduit » or « hypothèse » SHALL either be left out of the video or be presented as such.

#### Scenario: Budget to be confirmed
- **WHEN** the deliverable has « Budget : À préciser » and the scenario has a budget scene
- **THEN** the scene says that the budget is still to be confirmed and gives no amount

### Requirement: Written for the client and management
The video SHALL be in French and in plain words: the need, the decisions and why, the result of the phase, what is still open and what comes next. It SHALL NOT show file names, internal step names or the raw questions and answers.

#### Scenario: Scenario brief
- **WHEN** the agent asks for the brief of a phase's video
- **THEN** the brief names this audience, these contents and what to leave out

### Requirement: The user approves the scenario first
Nothing SHALL be rendered before the user has seen every scene's on-screen text and narration and approved them. A scenario changed after its approval SHALL need a new approval.

#### Scenario: Rendering without approval
- **WHEN** rendering is asked for a scenario the user has not approved
- **THEN** it is refused and the agent is told to ask the user

#### Scenario: Correction asked
- **WHEN** the user answers « Corriger » with what to change
- **THEN** the agent saves the corrected scenario and asks again

### Requirement: Two to three minutes
The finished video SHALL last between 120 and 180 seconds, measured on the recorded narration. Outside these limits, the plugin SHALL stop before rendering and give the measured length and the length of each scene.

#### Scenario: Narration too long
- **WHEN** the recorded narration lasts 214 seconds
- **THEN** no video is rendered and the agent is asked to shorten the scenario, with the length of each scene

### Requirement: Text always fits the screen
The plugin SHALL limit the text of each kind of scene and SHALL refuse a scenario over a limit, naming the scene, the field and the limit. It SHALL NOT cut a text without saying so.

#### Scenario: Slide with too many points
- **WHEN** a list scene has nine points and the limit is five
- **THEN** the scenario is refused and names that scene and the limit

### Requirement: One voice from start to end
The narration SHALL use the voice of the spoken summaries, and the same voice for every scene. When that voice fails partway, the whole narration SHALL be recorded again with the next one, and the answer SHALL say so. Without any voice, no video SHALL be made.

#### Scenario: Speech server stops partway
- **WHEN** the chosen voice records three scenes, then fails
- **THEN** all the scenes are recorded with the next voice, and the user is told which one

### Requirement: Rendering in the background
Rendering SHALL NOT block the chat or the page. Its state (waiting, narration, pictures, rendering, done or failed) SHALL be readable while it runs, one video at a time on the computer.

#### Scenario: Asked during another rendering
- **WHEN** a video is asked for while another is being rendered
- **THEN** it is refused, and the answer names the project and phase being rendered

#### Scenario: Hermes closed during the rendering
- **WHEN** Hermes stops during a rendering and starts again
- **THEN** the video shows as interrupted and can be started again without a new approval

### Requirement: Versions kept in the phase's folder
Each rendering SHALL give a new numbered version in the phase's `video/` folder, with the approved scenario beside it. An earlier version SHALL NOT be overwritten. A failed rendering SHALL leave no video file.

#### Scenario: Second rendering
- **WHEN** the video of phase 1 is made again
- **THEN** V1 stays, V2 is added, and the page offers V2

#### Scenario: Rendering fails
- **WHEN** the renderer stops with an error
- **THEN** the user is told in French what failed, and no incomplete video is left in the folder

### Requirement: Out-of-date video
A video SHALL be marked out of date when the phase's deliverable changed after the scenario was written, or when a step of the phase was reopened. It SHALL stay viewable.

#### Scenario: New version of the deliverable
- **WHEN** the fiche goes from V2 to V3 after the video of phase 1 was made
- **THEN** the video still plays and is marked « Pas à jour »

### Requirement: Pictures from the local ComfyUI are optional
When the user has turned it on, the plugin SHALL ask the ComfyUI of this computer for background pictures and one short opening clip. If it is off, does not answer or fails, the video SHALL be made with the plain slides and the user SHALL be told.

#### Scenario: ComfyUI not running
- **WHEN** pictures are turned on and ComfyUI does not answer
- **THEN** the video is made with the plain slides and the answer says why it has no pictures

#### Scenario: Address of another computer
- **WHEN** the ComfyUI address set is not on this computer
- **THEN** the plugin sends nothing to it and says that only a local ComfyUI is used

### Requirement: The computer's GPU is left as it is
The plugin SHALL NOT start or stop ComfyUI, nor unload another program's model. When pictures fail for lack of GPU memory, it SHALL say so and name what the user can do.

#### Scenario: GPU memory full
- **WHEN** a local language model fills the GPU and ComfyUI runs out of memory
- **THEN** the video is made with the plain slides, and the user is told to free the GPU and make it again if they want pictures

### Requirement: Generated pictures carry no information
Generated pictures and clips SHALL be decoration behind the slides. All text, figures and diagrams SHALL be drawn by the plugin, and the video SHALL say on its last scene that its pictures were generated by AI when it has any.

#### Scenario: Video with pictures
- **WHEN** a video is made with ComfyUI pictures
- **THEN** its text is readable over them, and its last scene has the notice
