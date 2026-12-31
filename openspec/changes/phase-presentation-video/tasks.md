# Tasks

## 1. Prove the renderer

- [ ] 1.1 In a temporary folder, render a 150 s, 1920×1080 test of three slides with sound using a pinned HyperFrames on this Windows computer; record the rendering time, file size, and whether it works with the network off, in design.md. Done when the MP4 plays with sound in step; if it fails, switch decision 5 to its fallback and prove that instead
- [ ] 1.2 Run `python testing/launch.py check` before any change and keep the result as the reference; done when every check passes

## 2. Scenario

- [ ] 2.1 Create `phase_video.py` with the scene kinds, their limits and `video_brief` (latest deliverables, sources of the phase only); a new check proves that V1 and other phases' files are left out
- [ ] 2.2 Add `video_scenario`: sources, limits and number check; checks cover a file of another phase, a missing file, nine points, an invented amount, and « 48 000 $ » against « 48000,00 $ »
- [ ] 2.3 Add the approval bound to the scenario's SHA-256; checks prove that rendering is refused without it and after a change
- [ ] 2.4 Refuse an unfinished phase or one without summary, including phase 5 between milestones; covered by a check

## 3. Narration

- [ ] 3.1 Add to `step_audio.py` a recording of several texts with one voice; a check makes the first voice fail at the fourth scene and expects one voice for all and a warning
- [ ] 3.2 Measure the scenes and enforce 120 to 180 s before rendering; a check with a simulated 214 s narration expects a refusal with each scene's length

## 4. Rendering

- [ ] 4.1 Write the slide templates in the phase colours of the page, with escaped text; verify by looking at one frame of each scene kind filled to its limits
- [ ] 4.2 Add `render`, the background job, the state file and the one-at-a-time lock; checks cover a second request, a failure that leaves no MP4, an interrupted job, and V2 beside V1
- [ ] 4.3 Simulate the renderer in `testing/sandbox.py` and document it in `docs/TESTING.md`; done when the video checks run with no entry in `outside_calls`
- [ ] 4.4 Detect an out-of-date video (new deliverable or reopened step); covered by a check

## 5. Installation

- [ ] 5.1 Add `/uqac init video` (prerequisites, approval, pinned local install, one trial); checks cover a missing Node.js or FFmpeg and a refusal
- [ ] 5.2 Add a check that plain `/uqac init` gives the same items, order and questions as the reference of task 1.2
- [ ] 5.3 Document the installation in `README.md`; verify the documented command against the code

## 6. Agent

- [ ] 6.1 Add the four actions to `uqac_project`'s schema and the offer after `phase_summary`; a check proves that `start_phase` works after « Plus tard », « Pas pour cette phase » and no answer
- [ ] 6.2 Add the video to `SOUL.md` and to the end of the six phase skills, in French; verify that each names the offer, the approval question and « only this phase's documents »

## 7. Page

- [ ] 7.1 Return each phase's video (version, length, date, state, out of date) in the `/phases` route; covered by a check
- [ ] 7.2 Add the « Vidéo de présentation » section with « Regarder », « Créer / Refaire la vidéo », progress and errors to `desktop/plugin.js`; verify each state in the page with sandbox data

## 8. ComfyUI

- [ ] 8.1 Add the settings, the loopback-only rule and the client for API workflows; checks with a simulated ComfyUI cover off, no answer, another computer's address, out of memory and success
- [ ] 8.2 Place the pictures and the opening clip behind the slides, with the AI notice; verify that text stays readable on a light and a dark picture
- [ ] 8.3 Document the settings in `README.md`; verify them on the user's ComfyUI, after they agree to free the GPU

## 9. Integration

- [ ] 9.1 Make the real video of one finished phase of a test project, without then with ComfyUI; done when it lasts 2 to 3 minutes and the user accepts it
- [ ] 9.2 Raise the version in `plugin.yaml`, `dashboard/manifest.json` and `agents/uqac/distribution.yaml` together, and run every check and `openspec validate phase-presentation-video --strict`; done when all pass
