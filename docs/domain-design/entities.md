# Entities and Value Objects — Chatterpy

_Part of the [Chatterpy domain design](README.md)._

Each concept lists the code that implements it today, so the model can be checked against `src/`.

## Entities

### Workspace

- **Description:** all the sessions one person has open, and which one is current.
- **Natural key:** none; it is identified by the process (CLI) or the browser tab (GUI) that holds it.
- **Attributes:** sessions — the sessions, in creation order; currentSessionId — the session receiving questions and
  documents.
- **Lifecycle:** created with one session when the chatbot starts or a browser tab opens; lost when the process stops
  or the tab closes.
- **Code:** `chatbot/session_manager.py` → `SessionManager`, held by `ChatBOT` in `chatbot/chatbot.py`.

### Session

- **Description:** one conversation thread with its name and its knowledge space.
- **Natural key:** none; identified by its SessionId.
- **Attributes:** id — SessionId; name — SessionName; knowledgeSpaceId — the ID of its knowledge space (same value as
  id); conversation — its Conversation.
- **Lifecycle:** created by the Workspace (at start, or on request); named once, from the first message; becomes current
  on creation or switch; deleted by the Workspace unless it is the last one.
- **Code:** `chatbot/session.py` → `Session`.

### Conversation

- **Description:** the history of one session and the way it is prepared for the model.
- **Natural key:** none; it belongs to exactly one session.
- **Attributes:** systemMessage — Instructions; history — list of Message; memoryPolicy — MemoryPolicy.
- **Lifecycle:** created empty with its session; grows with each question, context and answer; emptied by "clear";
  removed with its session.
- **Code:** `chatbot/conversation.py` → `Conversation`; the memory policies are in `memory/memory.py`.

### KnowledgeSpace

- **Description:** the documents of one session, stored as chunks in the vector store.
- **Natural key:** none; identified by KnowledgeSpaceId, equal to its session's ID.
- **Attributes:** id; name (default "Knowledge Space" + first 8 characters of the ID); collectionName (derived from the
  ID); embeddingProvider; embeddingModel; createdAt.
- **Lifecycle:** created with its session; its collection is created in the vector store the first time the session
  retrieves or ingests; receives chunks by ingestion; never deleted, not even when its session is.
- **Code:** `rag/knowledge_space.py` → `KnowledgeSpace` (metadata only). Storing and retrieving chunks is done by
  `rag/rag.py` → `RAG` and `databases/qdrant_db.py` → `QdrantDatabase`, opened on the knowledge space's collection.

## Value Objects

### SessionId / KnowledgeSpaceId

- **Description:** the unique identifier of a session, also used for its knowledge space.
- **Attributes:** value — a UUID.
- **Equality:** two IDs are equal when their UUIDs are equal.

### SessionName

- **Description:** the label of a session.
- **Attributes:** text — at most 40 characters plus "..." when shortened; default "Nuova chat".
- **Equality:** two names are equal when their text is equal.
- **Rule:** derived from the first message: whitespace collapsed, cut at 40 characters, trailing punctuation removed.

### Message

- **Description:** one element of a conversation.
- **Attributes:** role — Question, Answer, Context (retrieved context) or Summary; content — text.
- **Equality:** two messages are equal when role and content are equal.
- **Code:** LangChain's `HumanMessage` (Question), `AIMessage` (Answer) and `SystemMessage` (Context, Summary, and the
  system message).

### Instructions (system message)

- **Description:** how the model must behave; the same for every session.
- **Attributes:** text.
- **Code:** `system_message` in `config.yaml`.

### MemoryPolicy

- **Description:** which part of the history the model receives.
- **Attributes:** kind — buffer, window or summary; windowSize — number of exchanges for window (default 10).
- **Equality:** same kind and window size.
- **Code:** `memory/memory.py` → `BufferMemoryStrategy`, `WindowMemoryStrategy`, `SummaryMemoryStrategy`.

### Source

- **Description:** where a document comes from.
- **Attributes:** kind — PDF file, PDF folder or Wikipedia page; location — path or URL; for Wikipedia, the language
  edition taken from the URL.
- **Equality:** same kind and location.
- **Code:** `datasources/pdf_source.py` → `PDFSource`, `datasources/wikipedia_source.py` → `WikipediaSource`.

### Chunk

- **Description:** a piece of a document's text, the unit of storage and retrieval.
- **Attributes:** text — at most the configured number of tokens.
- **Equality:** same text. Two equal chunks can still be stored twice ([known limitation 5](../requirements/README.md#known-limitations)).

### RetrievedContext

- **Description:** the chunks closest to a question, given to the model.
- **Attributes:** chunks — up to `top_k_chunks`, most similar first.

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

| Service         | What it does                                                                                           | Code                                                   |
| --------------- | ------------------------------------------------------------------------------------------------------ | ------------------------------------------------------ |
| Answering       | Runs one question through retrieval, naming, memory policy and the chat model, and records the answer. | `ChatBOT.get_answer` in `chatbot/chatbot.py`           |
| Retrieval       | Returns the RetrievedContext of a knowledge space for a question.                                      | `RAG.get_context` in `rag/rag.py`                      |
| Ingestion       | Turns a Source into chunks and stores them in a knowledge space.                                       | `IngestionService` in `datawaeve/ingestion_service.py` |
| Summarising     | Replaces the older part of a history with a summary written by the chat model.                         | `SummaryMemoryStrategy` in `memory/memory.py`          |
| Chat model      | Generates an answer (streamed) or a complete reply from a list of messages.                            | `LLMProtocol` and its subclasses in `protocols/`       |
| Embedding model | Produces embeddings for chunks and questions.                                                          | `EmbeddingProtocol` in `embeddings/`                   |
