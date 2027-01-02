# Aggregates — Chatterpy

_Part of the [Chatterpy domain design](README.md)._

One aggregate per context that keeps state: the Model Gateway has none.

## Session (Conversation context)

- **Root:** `Session`
- **Members:** `Conversation`, `Message`; `SessionSettings`, with its `DecodingParameters`, and `MemoryPolicy` as values
- **Invariants:**
  - _A session belongs to exactly one user._ Only its owner can read it, ask questions in it, rename, clear or delete
    it.
  - _A session is named once automatically._ Its name changes from the default only with its first non-empty message;
    after that, only an explicit rename by its owner changes it. A name is at most 40 characters plus "...".
  - _A conversation belongs to one session._ Its messages are never sent to the model with another session's
    question.
  - _Only questions and answers are stored._ Retrieved context and summaries are built for one prompt and discarded;
    `Conversation` refuses to store them.
  - _A session's settings are its own._ They start as a copy of the defaults and change only for that session, from the
    next question. Its answers and summaries are written by the model they name; if that model is no longer available, the
    question is refused and nothing changes.
- **Commands:** CreateSession, RenameSession, DeleteSession, ClearConversation, ChangeSettings, AskQuestion.
- **References out:** `ownerId` (User) and `knowledgeSpaceId` (KnowledgeSpace), never the objects themselves.

## KnowledgeSpace (Knowledge context)

- **Root:** `KnowledgeSpace`
- **Members:** its Sources. Their chunks are kept in the vector store, not as domain objects.
- **Invariants:**
  - _A knowledge space belongs to exactly one session_, and its ID is that session's ID. Its owner is the session's
    owner.
  - _Only its owner can add documents to it or retrieve from it._
  - _A document is held once._ A Source with the same content hash as one already ingested, or being ingested, is
    refused.
  - _A Source's ingestion ends once._ A source moves from pending to ready, with its number of chunks, or to failed,
    with the reason; a failed source stays failed, and the document can be added again as a new source.
  - _Chunks are only added by ingestion._ They are removed only with their Source or their knowledge space.
  - _All chunks of a knowledge space are embedded with the same model and vector size_, the ones configured when its
    collection was created.
- **Commands:** IngestSource, Retrieve, DeleteKnowledgeSpace.
- **References in:** Session (by ID).

## User (Identity context)

- **Root:** `User`
- **Members:** none.
- **Invariants:**
  - _A username is unique._
  - _A password is stored only as a hash._
- **Commands:** RegisterUser, Authenticate.
- **References in:** Session and KnowledgeSpace (by `ownerId`).

## Consistency Between Aggregates

- **Session and KnowledgeSpace are created together**, in one step, with the same ID and owner.
- **Deleting a session deletes its knowledge space** as a reaction to `SessionDeleted`. The two aggregates are saved
  separately, so for a short time the knowledge space can outlive its session; this eventual consistency is accepted.
- **A source and its chunks are saved separately.** The source is recorded as pending before its chunks are stored,
  and marked ready or failed after. If the process stops in between, the source stays pending and blocks its document
  ([known limitation 14](../requirements/README.md#known-limitations)); step 3's background jobs detect such runs.

## Rules That Moved to the Clients

In Chatterpy 0.2.0 a Workspace aggregate (`SessionManager`) enforced two rules across all sessions. In the target
architecture the backend is stateless, so they become client behaviour:

- _A person always has at least one session_: a client creates one when the user's session list is empty.
- _Exactly one session is selected_: the web frontend or the CLI remembers the selected session and sends its ID with
  every request. When none is selected, because the client starts or its selected session was deleted, it selects the
  most recent session, or creates one if there are none (JS-023).
- _Every client sees the same sessions_ (from step 4, those of the same owner); each keeps its own selection.
