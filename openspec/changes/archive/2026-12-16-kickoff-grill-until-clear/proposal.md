## Why

The owner wants the kickoff Cadrage to go on until every point of the project is clear, not stop after 3 rounds.

## What Changes

- `skills/project-kickoff/SKILL.md` step A0: no limit on the number of rounds; after each round the agent checks a fixed list (goal, in scope, out of scope, audience, constraints, deadline, deliverable, existing sources) and asks again about every point with no answer, a vague answer or a contradiction. At most 5 questions per round stays, so each message stays readable for the local model. « vas-y » still lets the user adopt the recommendations.

## Capabilities

### New Capabilities

### Modified Capabilities

- `project-kickoff`: Cadrage until clear, no round limit.

## Impact

- A kickoff can take more chat turns.
