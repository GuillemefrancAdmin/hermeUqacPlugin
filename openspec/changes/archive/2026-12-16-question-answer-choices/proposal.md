## Why

The owner wants every Hermes agent that asks them a question to offer answer choices, so they can answer with one click or one number instead of writing. Today the chat agent asks open questions, the Cadrage asks questions with only a recommendation, and workers put open questions in card comments.

## What Changes

- New rule in both profiles' `SOUL.md` (`default`, `researcher`): every question to the user comes with 2 to 4 answer choices, recommended choice first. When the `clarify` tool is available, use it (at most 5 questions per call; the UI adds « Other » itself). Otherwise (card comment, Kanban result, plain message) write the choices as a numbered list and end with « Autre : précisez ». Never an open question without choices.
- Exception: a question that must have no recommendation (the project type) is written as text with numbered choices, because `clarify` always marks its first choice « (Recommended) ».
- `skills/project-kickoff/SKILL.md`: the Cadrage rounds give each question 2 to 4 lettered choices (A–D) with the recommended one marked; Q1 (project type) offers « A. Projet UQAC » / « B. Projet personnel » with no recommendation. The questions part B writes in `ANALYSIS.md` and in its result also carry choices.
- `skills/project-kickoff/templates/AGENTS.md`: a question to the user in a card comment carries numbered choices.

## Capabilities

### New Capabilities

### Modified Capabilities

- `main-agent`: questions with answer choices.
- `researcher-agent`: questions with answer choices.
- `project-kickoff`: Cadrage questions and the project type with choices.
- `project-tasks`: questions in card comments with choices.

## Impact

- Profiles created outside this repository (for example `specialistedo`, built by the `agentSpecialisteDo` project) do not get the rule from here; their builder card was asked to add it to its skill.
- The `clarify` label « (Recommended) » is in English (Hermes UI text); not changed.
- Projects already created keep their old `AGENTS.md`; the rule in `SOUL.md` still applies to their agents.
