# Aggregates — Chatterpy

_Part of the [Chatterpy domain design](README.md)._

## Workspace

- **Root:** `Workspace`
- **Members:** `Session`, `Conversation`, `Message`, `SessionName`
- **Invariants:**
  - _A workspace always has at least one session._ It is created with one, and deleting the last session is refused.
  - _Exactly one session is current._ A new session becomes current; deleting the current session makes another one
    current.
  - _A session is named once._ Its name changes from the default only with its first non-empty message.
  - _A conversation belongs to one session._ Its messages are never sent to the model with another session's
    question.
- **Commands:** CreateSession, SwitchSession, DeleteSession, ClearConversation, AskQuestion.
- **References out:** each Session holds the `KnowledgeSpaceId` of its knowledge space, never the knowledge space
  itself.

## KnowledgeSpace

- **Root:** `KnowledgeSpace`
- **Members:** `Chunk`
- **Invariants:**
  - _A knowledge space belongs to exactly one session_, and its ID is that session's ID.
  - _Chunks are only added._ Ingestion never removes or replaces chunks.
  - _All chunks of a knowledge space are embedded with the same model and vector size_, the ones configured when its
    collection was created.
- **Commands:** IngestSource, Retrieve.
- **References in:** Session (by ID), DataWaeve (by the session ID given with `--session`).

## Consistency Between Aggregates

The two aggregates are created together in one step (`SessionManager.create_session`), but they are not kept
consistent afterwards:

- Deleting a session does not delete its knowledge space.
- DataWaeve can create a knowledge space for an ID that no session has.

Both cases leave knowledge spaces that nothing can reach. With persistence (roadmap step 1), a `SessionDeleted` event
could trigger the removal of the knowledge space, giving eventual consistency.
