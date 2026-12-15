## REMOVED Requirements

### Requirement: Work done in the chat is tracked
**Reason**: The chat agent no longer does work in the chat (`main-agent`).
**Migration**: Replaced by « Work asked for in the chat runs in the background ».

## ADDED Requirements

### Requirement: Work asked for in the chat runs in the background
When the user asks in the chat for a project task to be done now, the chat agent SHALL unblock its card, or create it ready with an assignee, so a background worker runs it; it SHALL NOT do the task in the chat. The worker SHALL complete the card with a result naming what was produced and where. A stuck task SHALL get a comment with the question and stay blocked. Agents SHALL check the board for an existing card (or use an idempotency key) before creating one.

#### Scenario: Task asked for in chat
- **WHEN** the user asks in the chat to write a document for the project now
- **THEN** its card is ready with an assignee, a worker writes the document, and the card is completed with the file path in its result
