# Design

## Context

See proposal.md for the motivation. What shapes the approach:

- `phase_summary` (`uqac_agent.py`) already marks the point where a phase is finished and summed up; `phase_finished` handles the milestones of phase 5.
- `step_audio.speak(text, target)` records one text with the first voice that works. It falls back per call, so scenes recorded one by one could end up with different voices.
- The gateway runs from a read-only package, and a Desktop command must return within 60 s.
- `openspec/specs/uqac-setup` says that only `/uqac init` installs, and that flow is protected.
- The page can already open any file of the project (`POST /workspace/{id}/open`, `what: file`). Its audio player stops at 20 MB, which a video can exceed.
- On the author's computer: Node 24.22, FFmpeg 9.0.2, two 16 GB GPUs usually filled by a local language model, and ComfyUI 0.47 with API workflows for Qwen-Image and MiniMax-H3 HyperFlow. The saved HyperFlow workflow makes 864×480 clips of 56 frames at 24 images/s, about 2.3 s.

Tried (task 1.1), HyperFrames 0.10.85 on this Windows computer: a 150 s, 1920×1080, 30 images/s test of three slides with sound took 28 s with the network blocked, and gave a 5.25 MB H.264 + AAC file of exactly 150.0 s, its silences where expected and its accents correct. Installation: 22 s, 414 MB with its browser. The fallback of decision 5 is not needed. "Segoe UI" is replaced by an embedded Roboto.

Tried with the author's ComfyUI 0.47 and saved workflows, on one 16 GB GPU freed for the test: two Qwen-Image pictures (33 s with loading, then 17 s) and one MiniMax-H3 clip (40 s); the whole 128 s video took 176 s, against 79 s with plain slides.

## Goals / Non-Goals

**Goals:**
- The same scenario gives the same slides: layout belongs to the plugin, words to the agent.
- Wrong sources, wrong figures and wrong length are caught by code, not by the agent's care.
- The feature costs nothing to those who do not install it.

**Non-Goals:**
- Letting the agent write HTML or animation code.
- Proving that a sentence is true. Code checks sources and numbers; the user's approval covers the meaning.

## Decisions

### 1. A structured scenario, not free HTML
The agent sends a list of scenes; `phase_video.py` fills fixed HTML templates. Scene kinds: `titre`, `points`, `chiffres`, `comparaison`, `etapes`, `decision`, `suite`. Each has `texte` fields with limits, `narration` and `sources`. Values are escaped.

*Alternative*: the HyperFrames skill, where the agent writes each composition. More varied, but every video would look different, text could overflow, and it could not be checked.

### 2. New `uqac_project` actions
- `video_brief`: the phase's files (latest version of each deliverable, summaries, notes, user files), the audience, the scene kinds and limits.
- `video_scenario`: checks and saves the scenario; returns the text of the approval question.
- `video_render`: needs the user's answer as `gate`, like `card_done`; starts the job.
- `video_status`: the state; also records « Plus tard » and « Pas pour cette phase ».

The approval is bound to the SHA-256 of the scenario, so any later change needs a new one.

### 3. Number check
Numbers are extracted from the on-screen text and the narration, normalised (spaces, non-breaking spaces, decimal comma, trailing `,00`), and looked up in the text of the scene's sources. Word files are read as `read_document` does. Scene numbering and the phase number are exempt. Numbers written in words are not checked; the brief asks for digits.

### 4. Narration first, then the picture
Each scene is recorded, measured with ffprobe, and its length sets the scene's length (plus a short pause). The 120 to 180 s limit is checked before the slow part. `step_audio` gets a function that records a list of texts with one voice and starts the list again with the next voice on failure; `speak` keeps its behaviour.

### 5. HyperFrames as the renderer, behind one function
`render(folder, output)` is the only place that knows HyperFrames. It is installed with npm in `<plugin data>/video-renderer/`, version pinned in `phase_video.py` (`requirements.yaml` lists what plain `/uqac init` installs), and called by its local path, never `npx` with a download. Its fonts and animation library are kept locally so that rendering needs no network.

*Alternative*: pictures of the slides taken by headless Edge and joined by FFmpeg. No npm package, but only fades. It is the fallback if task 1.1 shows that HyperFrames is not reliable on Windows: only `render` and the installation item change, not the specs.

### 6. `/uqac init video`, outside the pending items
`/uqac init` already accepts item names. `video` is handled before the pending items are computed, and is not in that list. This respects « only `/uqac init` installs » without touching the protected flow; a check compares the plain list before and after.

*Alternative*: a seventh pending item. It would add a question for everyone and change the « 5 questions » of a fresh machine.

### 7. Background job with a state file
A thread runs the stages and writes `<phase>/video/etat.json` (stage, start, error). A file lock held by the rendering process, in the plugin's data, allows one rendering per computer, even with two profiles; Windows frees it when the process ends, so a state « running » without it is read as interrupted. The MP4 is written under a temporary name and renamed at the end.

Files: `<phase>/video/<AAAAMMJJ>_<CODE>_Presentation_V<n>.mp4` and its `.json` scenario. Narration and frames live in the plugin's data and are deleted after success.

### 8. ComfyUI through its local HTTP API
Off by default. Settings, under the plugin's entry in `config.yaml`: `video: {comfyui: http://127.0.0.1:8188, image_workflow: <file>, clip_workflow: <file>}`. Only loopback addresses are accepted. The user's own API-format workflows are used; the plugin replaces the prompt, size and seed, found by node type. One picture per scene kind that shows one, at most six, and one opening clip.

Prompts describe a mood and a subject, without names, amounts or text. Each picture has a time limit; the first failure stops the pictures and the video goes on without them.

*Alternative*: generating the whole video. These models cannot be trusted with exact French text, amounts or diagrams, and clips of about 2 s do not make 3 minutes.

### 9. Watching in Windows
« Regarder » uses the existing `open` route. Playing in the page would need streaming with ranges through the plugin's API, for little gain.

## Risks / Trade-offs

- [HyperFrames fails or is slow on Windows] → Task 1.1 tries it before anything else is built; decision 5 has the fallback.
- [A true number used in a wrong sentence] → The user approves the full text; the scene's sources are listed with it.
- [Confidential content shown to the client] → The brief excludes raw questions and answers, and the user approves every word.
- [Narration sent to Microsoft when no speech server is set] → Same as today's spoken summaries; the approval question says which voice will be used.
- [Rendering slows the computer] → One rendering at a time, with a limited number of workers.
- [Large files in the project folder] → Old versions are kept on purpose; the user may delete them.
- [The agent's work gets longer at the end of a phase] → One question, and the next phase does not wait.

## Migration Plan

Nothing to migrate. Existing finished phases can get a video from the page; the agent does not offer them one by one on resume. To go back, install the earlier version: the `video/` folders stay in the projects and are ignored.
