# Entities and Value Objects — Chatterpy

_Part of the [Chatterpy domain design](README.md)._

The concepts are grouped by bounded context, the same way the code is: each context is a package in `src/chatterpy/`
with its own `domain/`. Each concept describes the target model and the code that implements it today (paths under
`src/chatterpy/`), with the Chatterpy 0.2.0 code it replaces. Where the code still differs from the model, see
[Differences from Chatterpy 0.2.0](README.md#differences-from-chatterpy-020).

IDs (users, sessions, knowledge spaces), the session name, the system message and chunks are plain attributes, not
value objects: see [design decision 12](README.md#design-decisions).

## Conversation Context

Package `conversation/`: sessions, their history, and how a question becomes an answer.

### Session (entity, aggregate root)

- **Description:** one conversation thread, owned by a user, with its name and its knowledge space.
- **Natural key:** none; identified by its ID.
- **Attributes:** id — UUID; ownerId — the owner's ID; name — text; knowledgeSpaceId — the ID of its knowledge space
  (same value as id); settings — its SessionSettings; conversation — its Conversation; createdAt.
- **Name rule:** default "New chat", in the language of the interface. `nameFromFirstMessage` sets it from the first non-empty message: whitespace
  collapsed, cut at 40 characters plus "..." when shortened, trailing punctuation removed. `rename` sets it explicitly.
- **Settings rule:** the system message is not empty; each decoding parameter has a value it accepts; choosing a model also
  takes all the decoding parameters that model is configured with. A change applies from the next question.
- **Lifecycle:** created by its owner, together with its knowledge space; named once from the first message, or renamed
  by its owner; deleted by its owner, which also deletes its knowledge space.
- **Code:** `conversation/domain/session.py` → `Session` (`name_from_first_message`, `rename`,
  `choose_model`, `change_parameter`, `change_system_message`, `use_documents`), with no owner yet;
  kept by `conversation/ports/session_repository.py` → `SessionRepositoryPort`, in the database by
  `SqlAlchemySessionRepositoryAdapter` (in memory by `InMemorySessionRepositoryAdapter` in tests); created, listed, renamed, cleared, deleted and given other settings by
  `conversation/application/session_service.py` → `SessionService`, which names the session in every operation
  (0.2.0: `chatbot/session.py`, `chatbot/session_manager.py` → `SessionManager`, which held the current session).

### SessionSettings (value object)

- **Description:** how the answers of one session are written: which model, with which instructions, with or without its
  documents.
- **Attributes:** provider and model — which of the available models, by name; parameters — its DecodingParameters;
  systemMessage — text; ragEnabled — whether the answers use the session's documents.
- **Equality:** same values.
- **Defaults:** a new session copies those of `config.yaml` (`protocol`, `system_message`; RAG on). A session created
  before migration step 2 has none stored, and follows the defaults until a person sets one of its settings, even to the
  value of its default: then it keeps them all.
- **Code:** `conversation/domain/session_settings.py` → `SessionSettings`; the defaults are built by the composition root
  (`default_session_settings`); stored in the columns of `sessions` by `SqlAlchemySessionRepositoryAdapter` (0.2.0: none,
  one configuration for every session).

### DecodingParameters (value object)

- **Description:** how the chat model generates the text of an answer.
- **Attributes:** temperature, 0 to 2; maxTokens, 1 or more, or -1 for no limit; topK, 0 or more; topP, 0 to 1;
  repeatPenalty, 0 to 2; contextSize, 1 or more. Each is optional: without a value, the provider's default.
- **Equality:** same six values.
- **Rule:** a value out of range is refused, with a message that names the parameter and the values it accepts.
- **Boundary:** the Model Gateway receives them by name, so it does not depend on this type, and translates the names into
  each provider's. OpenAI and WatsonX have no top-k and no context size: the Model Gateway leaves them out.
- **Code:** `conversation/domain/decoding_parameters.py` → `DecodingParameters`; `from_values` reads them from the
  parameters of a model in `config.yaml` (0.2.0: none, a dictionary passed to the provider).

### Conversation (entity)

- **Description:** the history of one session.
- **Natural key:** none; it belongs to exactly one session.
- **Attributes:** history — list of Message; memoryPolicy — MemoryPolicy, the same for every session.
- **Rule:** only questions and answers are stored; retrieved context and summaries belong to one prompt.
- **Lifecycle:** created empty with its session; grows with each question and answer; emptied by "clear"; removed
  with its session.
- **Code:** `conversation/domain/conversation.py` → `Conversation` (0.2.0: `chatbot/conversation.py`, which also stored
  the retrieved context).

### Message (value object)

- **Description:** one element of a conversation, or of the prompt built for the model.
- **Attributes:** role — `user` (a question), `assistant` (an answer), `context` (retrieved context, for the current
  question only, never stored) or `summary` (written by the Summarising service, never stored); content — text;
  metadata — optional key-value data (for example the model that wrote an answer); createdAt.
- **Equality:** two messages are equal when role, content, metadata and creation time are equal.
- **Boundary:** no framework dependency. Translated into the Model Gateway's ChatMessage when a prompt is built.
- **Code:** `conversation/domain/message.py` → `Message`, `Role` (0.2.0: LangChain's `HumanMessage`, `AIMessage` and
  `SystemMessage`).

### MemoryPolicy (value object)

- **Description:** which part of the history the model receives.
- **Attributes:** kind — buffer, window or summary; windowSize — number of exchanges for window (default 10).
- **Equality:** same kind and window size.
- **Behaviour:** `select(history)` splits a history into the messages to summarise and those to send as they are:
  buffer keeps everything; window keeps the last windowSize exchanges, starting on a question; summary keeps
  everything up to four messages, then summarises all but the last two. The policy counts messages, not tokens
  ([known limitation 13](../requirements/README.md#known-limitations)).
- **Code:** `conversation/domain/memory_policy.py` → `MemoryPolicy`, `MemoryKind` (0.2.0: `memory/memory.py` →
  `BufferMemoryStrategy`, `WindowMemoryStrategy`, `SummaryMemoryStrategy`).

### Services

| Service     | What it does                                                                                                                                           | Code                                                                     | Code (0.2.0)                                  |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------ | --------------------------------------------- |
| Answering   | Runs one question through retrieval, naming, memory policy and the session's chat model; sends the context with the question only; records the answer. | `conversation/application/answering_service.py` → `AnsweringService`     | `ChatBOT.get_answer` in `chatbot/chatbot.py`  |
| Summarising | Replaces the older part of a history with a summary written by the session's chat model.                                                               | `conversation/application/summarising_service.py` → `SummarisingService` | `SummaryMemoryStrategy` in `memory/memory.py` |

## Knowledge Context

Package `knowledge/`: each session's documents, and the parts relevant to a question.

### KnowledgeSpace (entity, aggregate root)

- **Description:** the documents of one session, stored as chunks in the vector store.
- **Natural key:** none; identified by its ID, equal to its session's ID.
- **Attributes:** id — UUID; ownerId — the owner of its session; name (default "Knowledge Space" + first 8 characters
  of the ID); collectionName (derived from the ID); embedding — the Embedding its collection was created with;
  sources — its Sources, kept by their own repository; createdAt. Its chunks (pieces of
  document text, at most the configured number of tokens) are kept in the vector store, not as domain objects.
- **Lifecycle:** created with its session; its collection is created in the vector store the first time the session
  retrieves or ingests; receives chunks by ingestion; deleted, with its collection, when its session is deleted.
- **Rule:** its collection is searched, and receives new chunks, only with the embedding it was created with.
- **Code:** `knowledge/domain/knowledge_space.py` → `KnowledgeSpace` (no owner yet), kept by
  `knowledge/ports/knowledge_space_repository.py` → `KnowledgeSpaceRepositoryPort`
  (`SqlAlchemyKnowledgeSpaceRepositoryAdapter`); deleted with its sources and collection by
  `RetrievalService.delete_knowledge_space`; its chunks are stored and searched through `knowledge/ports/vector_store.py` → `VectorStorePort` (0.2.0:
  `rag/knowledge_space.py`, `rag/rag.py` → `RAG`, `databases/qdrant_db.py` → `QdrantDatabase`).

### Source (entity)

- **Description:** a document added to a knowledge space, and where it comes from.
- **Natural key:** its content hash, within its knowledge space; identified by its ID.
- **Attributes:** id — UUID; kind — PDF (a file, read from disk or uploaded) or Wikipedia page; name — file
  name or page title; location — path, file name or URL; contentHash — SHA-256 of the file's bytes, or of the
  normalised URL; status — pending, ready or failed; chunkCount; error — why ingestion failed; createdAt. For
  Wikipedia, the language edition is taken from the URL, which must be a Wikipedia page URL.
- **Rule:** a knowledge space holds a document once: a Source with the same content hash is refused, unless the
  earlier one failed.
- **Lifecycle:** recorded as pending when ingestion starts; ready, with its number of chunks, when they are stored;
  failed, with the error, otherwise. Deleted with its chunks, or with its knowledge space.
- **Code:** `knowledge/domain/source.py` → `Source`, `SourceKind`, `SourceStatus`, `content_hash` (`mark_ready`,
  `mark_failed`); kept by `knowledge/ports/source_repository.py` → `SourceRepositoryPort`
  (`SqlAlchemySourceRepositoryAdapter`), which raises `DuplicateSourceError`; recorded by `IngestionService`, which
  stores each chunk with the source's ID (0.2.0: `datasources/pdf_source.py` → `PDFSource`,
  `datasources/wikipedia_source.py` → `WikipediaSource`).

### Embedding (value object)

- **Description:** how the chunks of a knowledge space are turned into vectors; the _embedding settings_ of the
  glossary.
- **Attributes:** provider; model; vectorSize; distanceFunction.
- **Equality:** same four values. Chunks embedded with one Embedding cannot be compared with a question embedded with
  another.
- **Code:** `knowledge/domain/knowledge_space.py` → `Embedding`; the configured one comes from the `rag` section of
  `config.yaml`.

### ScoredChunk (value object)

- **Description:** a chunk found by a search, with how close it is to the question.
- **Attributes:** text; score — the similarity to the question: the higher, the closer. Its range depends on the
  embedding model and the distance function.
- **Code:** `knowledge/domain/scored_chunk.py` → `ScoredChunk`, returned by `VectorStorePort.search`.

### RetrievalSettings (value object)

- **Description:** how documents are split, embedded and retrieved.
- **Attributes:** enabled; topKChunks; minRelevanceScore (optional: without it, every chunk found is kept); chunkSize;
  chunkOverlap; embeddingProvider; embeddingApiUrl; embeddingModel; vectorSize; distanceFunction; storePath.
- **Code:** `rag` section of `config.yaml`, `core/config.py` → `RagConfig`; the composition root hands each value to
  the service or adapter that needs it.

### Services

| Service   | What it does                                                                                                                        | Code                                                              | Code (0.2.0)                                           |
| --------- | ----------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------- | ------------------------------------------------------ |
| Retrieval | Returns the chunks of a knowledge space closest to a question, most similar first, without those below the minimum relevance score. | `knowledge/application/retrieval_service.py` → `RetrievalService` | `RAG.get_context` in `rag/rag.py`                      |
| Ingestion | Turns a Source into chunks and stores them in a knowledge space.                                                                    | `knowledge/application/ingestion_service.py` → `IngestionService` | `IngestionService` in `datawaeve/ingestion_service.py` |

## Model Gateway Context

Package `model_gateway/`: one way to use chat and embedding models, whatever the provider. It has no aggregate and
keeps no state.

### ModelSettings (value object)

- **Description:** which model answers and how it generates text.
- **Attributes:** provider; apiUrl; modelName; parameters by name (the decoding parameters a session copies, and any other the
  provider accepts); projectId (WatsonX only).
- **Identity among the available models:** provider and modelName, the names a session chooses a model by.
- **Code:** `model_gateway/domain/model_settings.py` → `ModelSettings`, published by
  `model_gateway/ports/chat_model_factory.py`; built by the composition root from the `protocol` section and the `models`
  list of `config.yaml` (`core/config.py` → `ProtocolConfig`); translated into each provider's parameter names by the
  adapters in `model_gateway/adapters/`.

### ChatMessage (value object)

- **Description:** one message of a prompt, in the roles every chat model understands.
- **Attributes:** role — `system`, `user` or `assistant`; content — text.
- **Equality:** same role and content.
- **Boundary:** the language of `ChatModelPort`. Conversation translates its Messages into ChatMessages; the adapters
  translate ChatMessages to and from LangChain's message types. Keeping its own type means the Model Gateway depends
  on no other context.
- **Code:** `model_gateway/domain/chat_message.py` → `ChatMessage`, `ChatRole`; published by
  `model_gateway/ports/chat_model.py`.

### Services

| Service            | What it does                                                                                                                                                           | Code                                                                                                                                   | Code (0.2.0)                                     |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------ |
| Chat model         | Generates an answer, streamed as text fragments, or a complete reply.                                                                                                  | `model_gateway/ports/chat_model.py` → `ChatModelPort`; `Ollama`, `OpenAI` and `WatsonxChatModelAdapter` on `LangChainChatModelAdapter` | `LLMProtocol` and its subclasses in `protocols/` |
| Chat model factory | Lists the available chat models, and gives the one a session asks for, with its decoding parameters; the same one each time. Says which parameters a provider ignores. | `model_gateway/ports/chat_model_factory.py` → `ChatModelFactoryPort`; `LangChainChatModelFactoryAdapter`                               | `LLMProtocolFactory` in `protocols/`             |
| Embedding model    | Produces embeddings for chunks and questions, on its own provider and URL.                                                                                             | `model_gateway/ports/embedding_model.py` → `EmbeddingModelPort`; `OllamaEmbeddingModelAdapter`                                         | `EmbeddingProtocol` in `embeddings/`             |

## Identity Context

Package `identity/`, from roadmap step 4: who the users are.

### User (entity, aggregate root)

- **Description:** a registered person who owns sessions and knowledge spaces.
- **Natural key:** username.
- **Attributes:** id — UUID; username; email (optional at first); passwordHash; createdAt.
- **Lifecycle:** created by registration; authenticated at login; never deleted in the current scope.
- **Code:** none yet; arrives with roadmap step 4.
