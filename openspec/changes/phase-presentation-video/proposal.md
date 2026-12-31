# Proposal

## Why

When a phase ends, the client and UQAC management have to read its Word documents to know what was decided. A 2 to 3 minute video of each finished phase, made from that phase's own documents, gives them the essentials without reading.

## What Changes

- Once a phase is finished and summed up, the agent offers to make its presentation video. The user may refuse or postpone; the next phase is never held back.
- The agent writes a French scenario (scenes, on-screen text, narration) from the documents of that phase only. The user approves it before anything is rendered.
- The plugin renders an MP4 of 2 to 3 minutes in the background: slides in the phase's colour, with the plugin's existing French voice. It is kept in the phase's folder, one version per rendering.
- The page shows each phase's video: watch, state of the rendering, or ask for one. A video older than the phase's deliverable is marked as out of date.
- Optionally, the user's local ComfyUI makes the background pictures and one short opening clip. Without it, the video is made with the plain slides.
- The video renderer is installed only by `/uqac init video`. Plain `/uqac init` keeps the same items, questions and order.

Out of scope: a video of the whole project, a talking presenter, sending or publishing the video, subtitles, and starting ComfyUI or freeing GPU memory for it.

## Capabilities

### New Capabilities
- `phase-video`: the presentation video of a finished phase: when it is offered, its sources, scenario, approval, rendering, versions and optional ComfyUI pictures.

### Modified Capabilities
- `uqac-setup`: a new optional item, `video`, offered only when named in `/uqac init video`.
- `projects-page`: a phase's view shows its video and lets the user ask for one.
- `ai-testing`: the video renderer and ComfyUI are simulated in the sandbox.

## Impact

- **Code**: new `phase_video.py` and slide templates; new `uqac_project` actions in `uqac_agent.py`; a route in `dashboard/plugin_api.py`; the phase view in `desktop/plugin.js`; the agent's `SOUL.md` and the six phase skills; `testing/`.
- **Dependencies, only for those who want videos**: HyperFrames (Apache-2.0, 0.10.85 at the time of writing, needs Node.js 22.19 or later), its headless Chrome, and FFmpeg.
- **Privacy**: rendering and ComfyUI are local. The narration goes to the voice already chosen for the spoken summaries, which is Microsoft's when no speech server is set.
- **Disk**: each version of a video stays in the project folder.
