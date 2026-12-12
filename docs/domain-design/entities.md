# Entities and Value Objects — Chatterpy

_Part of the [Chatterpy domain design](README.md)._

Each concept describes the target model and lists the code that implements it in Chatterpy 0.2.0, so the model can be
checked against `src/`. Where they differ, see
[Differences from Chatterpy 0.2.0](README.md#differences-from-chatterpy-020).

## Entities

### User

- **Description:** a registered person who owns sessions and knowledge spaces.
- **Natural key:** username.
- **Attributes:** id — UUID; username; email (optional at first); passwordHash; createdAt.
- **Lifecycle:** created by registration; authenticated at login; never deleted in the current scope.
- **Code (0.2.0):** none; arrives with roadmap step 4.

### Session

- **Description:** one conversation thread, owned by a user, with its name and its knowledge space.
- **Natural key:** none; identified by its ID.
- **Attributes:** id — UUID; ownerId — the owner's ID; name — text; knowledgeSpaceId — the ID of its knowledge space
  (same value as id); conversation — its Conversation; createdAt.
- **Name rule:** default "Nuova chat". `nameFromFirstMessage` sets it from the first non-empty message: whitespace
  collapsed, cut at 40 characters plus "..." when shortened, trailing punctuation removed. `rename` sets it explicitly.
- **Lifecycle:** created by its owner, together with its knowledge space; named once from the first message, or renamed
  by its owner; deleted by its owner, which also deletes its knowledge space.
- **Code (0.2.0):** `chatbot/session.py` → `Session`, with no owner; sessions are created, listed and deleted by
  `chatbot/session_manager.py` → `SessionManager`, which also holds the current session.

### Conversation

- **Description:** the history of one session and the way it is prepared for the model.
- **Natural key:** none; it belongs to exactly one session.
- **Attributes:** systemMessage — text, the same for every session (`system_message` in `config.yaml`); history —
  list of Message; memoryPolicy — MemoryPolicy.
- **Lifecycle:** created empty with its session; grows with each question and answer; emptied by "clear"; removed
  with its session. Retrieved context is not stored in it.
- **Code (0.2.0):** `chatbot/conversation.py` → `Conversation`; the memory policies are in `memory/memory.py`. The
  retrieved context is stored in the history.

### KnowledgeSpace

- **Description:** the documents of one session, stored as chunks in the vector store.
- **Natural key:** none; identified by its ID, equal to its session's ID.
- **Attributes:** id — UUID; ownerId — the owner of its session; name (default "Knowledge Space" + first 8 characters
  of the ID); collectionName (derived from the ID); embeddingProvider; embeddingModel; createdAt. Its chunks (pieces of
  document text, at most the configured number of tokens) are kept in the vector store, not as domain objects.
- **Lifecycle:** created with its session; its collection is created in the vector store the first time the session
  retrieves or ingests; receives chunks by ingestion; deleted, with its collection, when its session is deleted.
- **Code (0.2.0):** `rag/knowledge_space.py` → `KnowledgeSpace` (metadata only, no owner, never deleted). Storing and
  retrieving chunks is done by `rag/rag.py` → `RAG` and `databases/qdrant_db.py` → `QdrantDatabase`, opened on the
  knowledge space's collection.

## Value Objects

IDs (users, sessions, knowledge spaces), the session name, the system message and chunks are plain attributes, not
value objects: see [design decision 12](README.md#design-decisions).

### Message

- **Description:** one element of a conversation, or of the prompt built for the model.
- **Attributes:** role — `user` (a question), `assistant` (an answer), `context` (retrieved context, for the current
  question only, never stored) or `summary` (written by the summary memory strategy); content — text; metadata —
  optional key-value data (for example the model that wrote an answer); createdAt.
- **Equality:** two messages are equal when role, content, metadata and creation time are equal.
- **Boundary:** a domain type with no framework dependency. The Model Gateway converts it to and from LangChain's
  message types.
- **Code (0.2.0):** LangChain's `HumanMessage` (user), `AIMessage` (assistant) and `SystemMessage` (context, summary,
  and the system message) are used directly.

### MemoryPolicy

- **Description:** which part of the history the model receives.
- **Attributes:** kind — buffer, window or summary; windowSize — number of exchanges for window (default 10).
- **Equality:** same kind and window size.
- **Behaviour:** `select(history)` splits a history into the messages to summarise and those to send as they are:
  buffer keeps everything; window keeps the last windowSize exchanges, starting on a question; summary keeps
  everything up to four messages, then summarises all but the last two. The summary itself is written by the
  Summarising service, which needs the chat model.
- **Code:** `conversation/domain/memory_policy.py` → `MemoryPolicy`; the summary in
  `conversation/application/summarising_service.py` → `SummarisingService` (0.2.0: `memory/memory.py` →
  `BufferMemoryStrategy`, `WindowMemoryStrategy`, `SummaryMemoryStrategy`).

### Source

- **Description:** where a document comes from.
- **Attributes:** kind — PDF file, PDF folder or Wikipedia page; location — path or URL; for Wikipedia, the language
  edition taken from the URL.
- **Equality:** same kind and location.
- **Code:** `datasources/pdf_source.py` → `PDFSource`, `datasources/wikipedia_source.py` → `WikipediaSource`.

### ModelSettings

- **Description:** which model answers and how it generates text.
- **Attributes:** provider; apiUrl; modelName; parameters (temperature, max tokens, top-k, top-p, repeat penalty, context
  size); projectId (WatsonX only).
- **Code:** `protocol` section of `config.yaml`, `core/config.py` → `ProtocolConfig`.

### RetrievalSettings

- **Description:** how documents are split, embedded and retrieved.
- **Attributes:** enabled; topKChunks; chunkSize; chunkOverlap; embeddingProvider; embeddingModel; vectorSize;
  distanceFunction; storePath.
- **Code:** `rag` section of `config.yaml`, `core/config.py` → `RagConfig`.

## Domain Services

Operations that do not belong to a single entity.

| Service         | What it does                                                                                           | Code (0.2.0)                                           |
| --------------- | ------------------------------------------------------------------------------------------------------ | ------------------------------------------------------ |
| Answering       | Runs one question through retrieval, naming, memory policy and the chat model, and records the answer. | `ChatBOT.get_answer` in `chatbot/chatbot.py`           |
| Retrieval       | Returns the chunks of a knowledge space closest to a question, most similar first.                     | `RAG.get_context` in `rag/rag.py`                      |
| Ingestion       | Turns a Source into chunks and stores them in a knowledge space.                                       | `IngestionService` in `datawaeve/ingestion_service.py` |
| Summarising     | Replaces the older part of a history with a summary written by the chat model.                         | `SummaryMemoryStrategy` in `memory/memory.py`          |
| Chat model      | Generates an answer (streamed) or a complete reply from a list of messages.                            | `LLMProtocol` and its subclasses in `protocols/`       |
| Embedding model | Produces embeddings for chunks and questions.                                                          | `EmbeddingProtocol` in `embeddings/`                   |
