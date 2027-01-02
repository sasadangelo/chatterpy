# Migration Plan — Chatterpy to the Target Architecture

_Last updated: 2027-01-02_

## Overview

This plan moves Chatterpy from its current layout (version 0.2.0) to the [target architecture](architecture/README.md):
a hexagonal backend organised by bounded context, exposing an HTTP API used by a new web frontend and by command-line
clients. It is split into small steps. After each step the application works, the tests pass, and the change can be
explained in one lesson of the [roadmap](ROADMAP.md). Steps 0 to 5 are lessons 12 to 18; step 6 is not a lesson of
this tutorial: it happens in the Golem project, and Chatterpy only follows it.

## Current State Assessment

### What already fits the target

- **Folders roughly follow the bounded contexts.** Conversation is `chatbot/` and `memory/`; Knowledge is `rag/`,
  `databases/`, `datasources/` and `datawaeve/`; Model Gateway is `protocols/` and `embeddings/`.
- **No circular dependencies** between packages.
- **Ports already exist in places:** `LLMProtocol` with one adapter per provider and a factory; `Source` with PDF and
  Wikipedia implementations; `BaseChatMemoryStrategy` with three strategies.
- **Ingestion logic is already shared** between the GUI and DataWaeve (`IngestionService`).

### What does not fit

| #   | Problem                                                                                                                                                            | Where                                  | Fixed in         |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------- | ---------------- |
| P1  | `ChatBOT` mixes answering, session management, a cache of RAG instances, and ingestion with temporary files. Conversation depends on Knowledge's concrete classes. | `src/chatbot/chatbot.py`               | Step 0.3         |
| P2  | No vector store port: `RAG` uses `QdrantDatabase` directly; `Database` declares only `store`.                                                                      | `src/rag/rag.py`, `src/databases/`     | Step 0.4         |
| P3  | Global configuration loaded at import time and read by 18 modules; every class builds its own dependencies; `config.yaml` is found only when starting from `src/`. | `src/core/config.py` and its users     | Step 0.2         |
| P4  | No tests.                                                                                                                                                          | —                                      | Step 0.1 onwards |
| P5  | Ollama embeddings use the chat provider's URL (`protocol.api_url`), which is wrong when the chat provider is not Ollama.                                           | `src/embeddings/embedding_protocol.py` | Step 0.5         |
| P6  | Top-level packages with generic names (`core`, `gui`, `memory`) directly in `src/`, with no `chatterpy` package.                                                   | `src/`                                 | Step 0.1         |
| P7  | `datawaeve/` mixes the ingestion service and the CLI.                                                                                                              | `src/datawaeve/`                       | Step 0.3         |
| P8  | Unused heavy dependencies: `torch`, `llama_cpp_python`, `fastapi` (not imported anywhere yet).                                                                     | `pyproject.toml`                       | Step 0.1         |
| P9  | Sessions live in process memory, with the current session held by the backend.                                                                                     | `src/chatbot/session_manager.py`       | Steps 1 and 3    |
| P10 | The domain uses LangChain message types; retrieved context is stored in the history.                                                                               | `src/chatbot/`, `src/memory/`          | Step 0.6         |
| P11 | Retrieval adds the closest chunks to every question, however far they are from it ([known limitation 12](requirements/README.md#known-limitations)).               | `knowledge/application/`               | Steps 2 and 6    |
| P12 | Memory policies count messages, not tokens: a long conversation can exceed the model's context ([known limitation 13](requirements/README.md#known-limitations)).  | `conversation/domain/memory_policy.py` | Step 2           |

## Steps at a Glance

```mermaid
flowchart LR
    S0["Step 0<br/>Restructure<br/>(no new features)<br/>Lesson 12"] --> S1["Step 1<br/>SQLite persistence<br/>Lesson 13"]
    S1 --> S2["Step 2<br/>Per-session settings<br/>Lesson 14"]
    S2 --> S3["Step 3<br/>FastAPI backend<br/>Lesson 15"]
    S3 --> S4["Step 4<br/>Identity and ownership<br/>Lessons 16-17"]
    S4 --> S5["Step 5<br/>Web client shared with Golem,<br/>Streamlit removed<br/>Lesson 18"]
    S5 -.-> S6["Step 6<br/>Knowledge and Identity<br/>move to Golem<br/>(Golem project, not a lesson)"]
```

## Step 0 — Restructure without changing behaviour (Lesson 12)

**Goal:** bring the code that exists today to the target architecture and domain model before adding features. The
CLI, Streamlit and DataWaeve keep their features; the only behaviour changes are fixes the new model implies (retrieved
context not stored, a deleted session's knowledge space deleted). Ownership is the one part of the domain model left
for later, because it needs users (step 4). Each sub-step is one commit.

### 0.1 — Package, tests and dependencies

- Move all packages under `src/chatterpy/` and switch imports to `chatterpy.…`. The package is installed by
  `uv sync`; the applications run from the project root (`uv run chatterpy`, `uv run datawaeve`, Streamlit on
  `src/chatterpy/interfaces/streamlit/app.py` since 0.3), with `config.yaml` and `.env` in the root.
- Remove `torch` and `llama_cpp_python` from `pyproject.toml`; leave `fastapi` until step 3, or remove it now and add it
  back then.
- Replace black, isort, flake8 and pyupgrade with ruff in pre-commit (see the [tech stack](tech-stack.md)); run mypy
  on `src/` through uv. Add import-linter with the contracts that hold today (entry points are not imported, `core`
  depends on no other package); each later sub-step adds the
  [dependency rules](architecture/layer-map.md#dependency-rules) of the packages it creates.
- Create `tests/unit/` and write characterisation tests for the pure logic that exists today: session naming, the
  memory strategies, Wikipedia URL validation, the knowledge space collection name.

**Done when:** the three applications start from the project root, and the tests pass in pre-commit or CI.

### 0.2 — Composition root and configuration

- Stop creating `chatterpy_config` at import time. `bootstrap.py` loads the settings (path from `CHATTERPY_CONFIG`,
  default `config.yaml` in the project root) and passes them to the classes that need them.
- Factories (`LLMProtocolFactory`, `EmbeddingProtocolFactory`, `MemoryFactory`) receive settings as arguments instead of
  reading the global.

**Done when:** no module outside `core/` and `bootstrap.py` imports the settings object.

### 0.3 — Split `ChatBOT` and DataWaeve

- `conversation/domain/`: `Session` and `Conversation`, moved.
- `conversation/application/session_service.py`: today's `SessionManager` merged with the session methods of
  `ChatBOT` (create, switch, delete, list, clear).
- `conversation/application/answering_service.py`: today's `get_answer`.
- `knowledge/application/ingestion_service.py`: today's `IngestionService`, plus `ingest_pdf` and `ingest_wikipedia`
  from `ChatBOT`. It accepts file content and a name, so temporary files become an adapter detail.
- `knowledge/application/retrieval_service.py`: today's `RAG`, plus the per-knowledge-space cache that is in `ChatBOT`,
  and the knowledge spaces that `SessionManager` kept. It implements the `RetrievalPort`
  (`conversation/ports/retrieval.py`) through which `SessionService` creates a session's knowledge space and
  `AnsweringService` retrieves context.
- `knowledge/domain/`: `KnowledgeSpace`, moved.
- `interfaces/datawaeve/`: the DataWaeve CLI (argument parsing and printing only).
- `interfaces/cli/` and `interfaces/streamlit/`: today's `chatterpy_app.py` and `gui/`, now calling the services.
  Uploads from the chat call `IngestionService` directly, so Conversation no longer deals with ingestion.
- `databases/` and `datasources/` stay in place until 0.4, `protocols/` and `embeddings/` until 0.5, `memory/` until
  0.6.

**Done when:** `ChatBOT` no longer exists, and `conversation` imports from `knowledge` only through a `RetrievalPort`.

### 0.4 — Knowledge ports

Ports end in `Port`, adapters in `Adapter`, named after the technology they use (`QdrantVectorStoreAdapter`).

- `knowledge/ports/vector_store.py`: `VectorStorePort` with add chunks, search and close; a collection is created when
  first used. `QdrantDatabase` becomes `adapters/qdrant_vector_store.py` (`QdrantVectorStoreAdapter`), keeping the
  client shared by every adapter on the same folder.
- `knowledge/domain/source.py`: `Source` (kind PDF or Wikipedia, location, uploaded content) and the Wikipedia URL
  rule. `knowledge/ports/source_loader.py`: `SourceLoaderPort`, implemented by `PdfSourceLoaderAdapter` and
  `WikipediaSourceLoaderAdapter`.
- `knowledge/ports/text_splitter.py`: `TextSplitterPort`, implemented by `TokenTextSplitterAdapter`.
- In-memory vector store, loader and splitter fakes for unit tests of ingestion and retrieval; integration tests for the
  Qdrant and PDF adapters on temporary folders.
- The Wikipedia adapter sends a user agent that names Chatterpy and its URL: Wikipedia refuses generic ones.
- `rag.qdrant_collection` is no longer read: every knowledge space has its own collection. It stays in the settings
  until the release of 0.4.0, so existing `config.yaml` files keep loading.

**Done when:** `knowledge/application` imports no Qdrant or LangChain module (checked by import-linter).

### 0.5 — Model Gateway ports and the embeddings URL

- `model_gateway/ports/`: `ChatModelPort` (invoke, stream) and `EmbeddingModelPort` (embed documents, embed a query),
  from today's `LLMProtocol` and `EmbeddingProtocol`; providers move to `adapters/` (`OllamaChatModelAdapter`,
  `OpenAIChatModelAdapter`, `WatsonxChatModelAdapter`, `OllamaEmbeddingModelAdapter`), built by
  `adapters/factory.py`. `protocols/` and `embeddings/` are removed.
- `ChatModelPort` still takes and returns LangChain messages until 0.6; `EmbeddingModelPort` uses only `str` and
  `float`. `QdrantVectorStoreAdapter` receives an `EmbeddingModelPort` and wraps it in the interface LangChain's
  Qdrant store needs.
- Add an embedding URL setting (`rag.embedding_api_url`, defaulting to the Ollama URL) and use it instead of
  `protocol.api_url`.
- import-linter: the other packages use only `model_gateway.ports`; the Model Gateway imports no other context; its
  ports import no provider library, and `EmbeddingModelPort` no LangChain at all.

**Done when:** embeddings work with `protocol.name: openai` and a local Ollama for embeddings; `src/chatterpy` has no
`protocols/` or `embeddings/` package.

### 0.6 — Domain messages

- Define `conversation/domain/message.py` with roles user, assistant, context and summary. The Model Gateway gets a
  message type of its own, `ChatMessage` (roles system, user, assistant), in `model_gateway/ports/chat_model.py`: it
  is Conversation's supplier, so it cannot use Conversation's types. `conversation/application/prompt.py` translates
  `Message` to `ChatMessage` (context and summary become system messages); `LangChainChatModelAdapter`, the base of the
  three provider adapters, translates `ChatMessage` to and from LangChain. `ChatModelPort.stream` yields text
  fragments.
- Keep retrieved context out of the stored history: pass it to the model for the current question only, just before
  the question (fixes [known limitation 1](requirements/README.md#known-limitations)). `Conversation` refuses to store
  context and summary messages.
- `memory/` moves into Conversation: `conversation/domain/memory_policy.py` → `MemoryPolicy` (kind buffer, window or
  summary; window size) chooses the messages to keep and those to summarise; `SummarisingService` in
  `conversation/application` writes the summary through `ChatModelPort`. It moves only now because it works on
  LangChain messages until `Message` exists, and the summary needs the Model Gateway of 0.5.
- import-linter: Conversation imports no LangChain; its domain does not import the Model Gateway; the Model Gateway's
  ports import no LangChain.

**Done when:** `memory/` no longer exists; `conversation/domain` and `conversation/application` import no LangChain
module; the requirements' known
limitation 1 is closed.

### 0.7 — Session aggregate; the selected session moves to the interfaces

- `Session` becomes the aggregate root: it owns its name rule (`name_from_first_message`, `rename`) and its
  Conversation.
- `conversation/ports/session_repository.py`: `SessionRepositoryPort` (save — add or update —, get, list, delete),
  with `conversation/adapters/in_memory_session_repository.py` → `InMemorySessionRepositoryAdapter`.
  `SessionManager` disappears: its list of sessions becomes the repository, its "current session" moves to the
  interfaces. `AnsweringService` loads and saves the session through the repository.
- `SessionService` and `AnsweringService` take a session ID in every operation, and raise `SessionNotFoundError` for an
  unknown one; "switch" and the "last session cannot be deleted" rule are removed. The chat CLI keeps the selected
  session in a variable, Streamlit in its session state. Each interface creates a session when the list is empty,
  also after its last session is deleted.
- Deleting a session also deletes its knowledge space and its vector store collection (fixes
  [known limitation 4](requirements/README.md#known-limitations)). `RetrievalPort` gains delete knowledge space,
  `VectorStorePort` delete collection. A Qdrant client opened only to delete a collection is released again, so a chat
  with RAG disabled still leaves the folder free for DataWaeve.

**Done when:** no service holds a current session; the application services match the
[domain design](domain-design/README.md) except for ownership; step 1 only has to add SQLite adapters.

## Step 1 — SQLite persistence (Lesson 13)

- SQLite adapters (SQLAlchemy 2, schema managed by Alembic) for `SessionRepositoryPort`, from step 0.7, and for the new
  `KnowledgeSpaceRepositoryPort` and `SourceRepositoryPort`.
- Persist sessions, messages, knowledge spaces and source metadata; restore them at start.
- Record each ingested source with type, name, URI and status, so a session's documents can be listed, and duplicate
  ingestion can be detected (known limitations 5 and 6).

**Done when:** sessions and their documents survive a restart; integration tests run against a temporary SQLite file.

**Done** ([database design](db-design.md)):

- One SQLite file, `database.url` in `config.yaml` (default `~/.chatterpy/chatterpy.db`), through SQLAlchemy 2 (sync).
  `core/database.py` creates the engine, with foreign keys on and WAL, so the chat and DataWaeve can share the file.
- Each context declares its own tables, with its own declarative base, in its adapters:
  `conversation/adapters/sqlalchemy_models.py` (sessions, messages) and `knowledge/adapters/sqlalchemy_models.py`
  (knowledge spaces, sources). No foreign key crosses the two.
- Adapters: `SqlAlchemySessionRepositoryAdapter`, `SqlAlchemyKnowledgeSpaceRepositoryAdapter`,
  `SqlAlchemySourceRepositoryAdapter`, one transaction per call. Saving a session inserts only its new messages.
- Alembic migrations in `chatterpy/migrations/` (revision `0001`, the schema of `sql/schema.sql`); the composition root
  upgrades the database at start, `alembic.ini` serves the command line.
- `Source` becomes an entity with status (pending, ready, failed), chunk count and content hash; each chunk records
  its source's ID in the vector store. A duplicate is refused by a partial unique index (fixes
  [known limitation 5](requirements/README.md#known-limitations)); the CLI's `/sources` and the GUI's sidebar list a
  session's documents (half of limitation 6: removing one is left to step 3).
- A knowledge space records its embedding settings; a session embedded with another model is neither searched nor
  given new documents.
- DataWaeve refuses a session that does not exist (fixes limitation 3), turns a folder into one document per file, and
  exits with an error when a document could not be added. Sessions now survive the chatbot, so DataWaeve can ingest
  into any session while the chatbot is stopped (limitation 2 remains while it runs).
- The interfaces select the most recent session at start. 17 import-linter contracts, 134 tests.

## Step 2 — Per-session settings (Lesson 14)

- `SessionSettings` value object: provider, model, decoding parameters, system prompt, RAG enabled. `config.yaml` provides the
  defaults. **Done:** `conversation/domain/session_settings.py`, owned by `Session`, which takes the system message from
  `Conversation`. A new session copies the defaults and keeps them in new columns of `sessions` (Alembic revision `0003`);
  an existing session has none stored and follows the file until a person sets one of its settings, even to the value of
  its default: `SessionRepositoryPort.save_settings` then stores them all. `rag.enabled: false` still
  turns RAG off for every session. The decoding parameters (temperature, max tokens, top-k, top-p, repeat penalty, context
  size) are a value object of their own, `DecodingParameters`, with their ranges; revision `0004` adds the columns of all but
  the temperature.
- `ChatModelFactoryPort` returns a chat model for the session's settings, cached by settings. **Done:**
  `LangChainChatModelFactoryAdapter` in the Model Gateway, whose `ModelSettings` describe the model of `protocol` and
  those of the optional `models` list of `config.yaml`. Each adapter leaves out the parameters its provider does not have:
  top-k and context size for OpenAI and WatsonX. Answers and summaries use the session's model; a model no longer
  in the file gives a message that asks to choose another one.
- CLI commands and Streamlit controls to read and change a session's settings. **Done.** In the CLI: `/settings`, `/model`
  (from a list, or `/model <number>`), one command for each decoding parameter (`/temperature`, `/max_tokens`, ...),
  `/system` and `/rag` (`interfaces/cli/session_settings.py`). In Streamlit: a
  panel in the sidebar (`interfaces/streamlit/settings_panel.py`) with the same settings, calling the same
  `SessionService`. Its widgets have no callbacks, because Streamlit can interrupt a run before they have stored a change:
  each run of the page compares them with the value they were last given. Integration tests drive the page with
  Streamlit's `AppTest`.
- Relevance threshold for retrieval: `VectorStorePort.search` returns each chunk with its similarity score, and
  `RetrievalService` keeps only the chunks at or above `rag.min_relevance_score` (in `config.yaml`; unset keeps every
  chunk, as today). When no chunk is left, the question gets no context. The score depends on the embedding model and
  the distance function, so the default is chosen for the default model and documented next to it. This is the first
  half of known limitation 12; the second, follow-up questions searched without the history, is left to step 6, where
  the agent chooses the query. **Done:** `search` returns `ScoredChunk`s (`knowledge/domain/scored_chunk.py`), and each
  retrieval logs how many chunks it kept and the best score. `config.yaml` sets 0.68, measured with
  `embeddinggemma-2:570m` and cosine ([how it was chosen](Configure.md#minimum-relevance-score)); a file without the
  setting keeps every chunk.
- Default session name and documents from the CLI (known limitation 7). **Done:** the default name is "New chat", and
  Alembic revision `0002` renames the sessions still called "Nuova chat", which keep taking their name from the first
  message; migrations run with foreign keys off, or SQLite would delete the messages of a table it copies. `/add` in the
  chat CLI (`interfaces/cli/add_documents.py`) adds a PDF file, a folder or a Wikipedia page to the current session;
  finding the PDF files at a path is shared with DataWaeve (`interfaces/pdf_files.py`). It is the last feature of the
  chat CLI, replaced in step 3.
- Token budget for the prompt (P12, known limitation 13): `ChatModelPort` gains `count_tokens(messages)`, since each
  provider has its own tokenizer; the context size is one of the session's settings. The budget is the context
  size minus the room for the answer (max tokens), the system message and the retrieved context. After the memory
  policy has chosen the messages, `AnsweringService` keeps the most recent ones that fit: with the summary policy the
  older ones are summarised, with the others they are dropped. A question that alone exceeds the budget is refused
  with a clear message instead of being sent.

**Done when:** two sessions can use two different models in the same run; a greeting in a session with documents
gets no retrieved context, while a question about the documents does; a long conversation with a small-context model
never sends a prompt larger than its context (unit tests with a fake token counter).

## Step 3 — FastAPI backend (Lesson 15)

- `interfaces/api/`: the Chat API follows Golem's conversation contract
  ([ADR-013](architecture/decisions.md#adr-013--the-chat-api-follows-golems-conversation-contract)): Chatterpy is the
  agent `chatterpy`, with its status, its conversations (create, list, delete) and the chat WebSocket
  (`/chat/chatterpy?conversation_id=…`, text in, one fragment per frame, `[DONE]`). Renaming a conversation and listing
  its messages are proposed to Golem as extensions of the contract, then implemented in both.
- RAG API, Chatterpy's own: knowledge spaces, upload documents, ingest URLs, list and delete sources. Designed with
  `/api-design` so that it can become the REST interface of the Golem knowledge service unchanged (ADR-014).
- Ingestion as background jobs with source status `pending`, `ready`, `failed` (ADR-012).
- `clients/cli/`: DataWaeve rewritten as an HTTP client of the RAG API with Typer and httpx. DataWaeve no longer opens
  Qdrant, which removes known limitations 2 and 3. The chat CLI is replaced by the `golem` CLI.
- Streamlit stays in-process (ADR-003).
- Docker Compose for the backend and Qdrant server; Ollama stays native on the host.

**Done when:** `golem chat --id chatterpy` and the `golem conv` commands work against Chatterpy, DataWaeve works through
the RAG API, and API contract tests pass.

## Step 4 — Identity and ownership (Lessons 16–17)

Two lessons: **lesson 16, registered users**, is the `identity` context, the owner ID recorded on new data, and an API
that requires authentication; **lesson 17, authorization and tenancy**, makes every operation check the owner, so that
users are isolated, and prepares roles and sharing.

- `identity` context: registration, login, password hashing (pwdlib, Argon2), token issuing and checking (PyJWT).
  Built to be extracted and reused by Golem and other projects
  ([ADR-015](architecture/decisions.md#adr-015--identity-is-self-contained-ready-to-be-extracted-and-reused)): its own
  ports, adapters, settings and tables; a FastAPI router and a "current user" dependency as its inbound adapter; an
  import-linter contract so that it imports no other context and no context imports it.
- Sessions, knowledge spaces and sources get an owner ID; application services check it on every operation.
- The API requires authentication; DataWaeve logs in.

Knowledge isolation is the part that moves to Golem with the knowledge service (ADR-014): retrieved documents there
reach agents that can act, so it must hold without relying on the client.

**Done when:** a user cannot see or change another user's sessions, knowledge spaces or sources, as shown by unit
tests on the services and API tests; a test mounts the `identity` router in an empty FastAPI app, with no other
Chatterpy module, and registers and logs in a user.

## Step 5 — Web client shared with Golem; Streamlit removed (Lesson 18)

- A ChatGPT-style web client, used by Chatterpy and Golem through the same contract (ADR-013). It starts in
  `clients/web/` of this repository and moves to its own repository later, when Golem uses it:
  conversation sidebar, chat area with streaming, composer, settings panel and knowledge management page, in React,
  Vite and TypeScript ([tech stack](tech-stack.md)). It shows Golem's richer events (tools, skills, tasks) when it
  talks to Golem, and only messages when it talks to Chatterpy.
- When it covers every Streamlit feature, delete `interfaces/streamlit/` and the Streamlit dependency.

**Done when:** all user job stories in the [requirements](requirements/job-stories.md) are possible from the web
client.

## Step 6 — Knowledge and Identity move to Golem (Golem project)

Not a lesson of this tutorial and not work for this repository: the knowledge service, its MCP interface and the
`identity` package are built in the Golem project, where they are planned and released. Chatterpy's part is to use
them once they exist: an HTTP adapter for its `RetrievalPort`, and the `identity` package in place of its own context.
It is described here because the design of steps 2 to 4 prepares it.

- Extract the `knowledge` context into a service next to the [Golem Control Plane](https://github.com/sasadangelo/golem-control-plane), with Qdrant in server
  mode ([ADR-014](architecture/decisions.md#adr-014--knowledge-is-designed-to-become-a-golem-platform-service)).
- Add an MCP server interface for agents (search a knowledge space, list its sources) next to the REST RAG API.
- Golem agents add the service to `mcp_servers` in their `config.yaml`: retrieval becomes a tool the agent calls when
  it needs it (agentic RAG), instead of a search before every answer, with a query it writes from the conversation
  (closes known limitation 12).
- Chatterpy uses the service through its `RetrievalPort`, with an HTTP adapter in place of the in-process one.
- `identity` moves to its own repository as an installable package (ADR-015); Chatterpy, the knowledge service and
  the Golem Control Plane use it, so all three accept the same users and tokens.

**Done when:** a Golem agent answers from a knowledge space filled with DataWaeve, Chatterpy still answers from the
same service, and the same user token is accepted by all three.

## File Mapping

Where today's code ends up. Paths on the right are under `src/chatterpy/` unless they start with `clients/`.

| Today (`src/`)                                   | Target                                                                                                                              | Step     |
| ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------- | -------- |
| `chatbot/chatbot.py`                             | `conversation/application/{session_service,answering_service}.py`, `knowledge/application/{ingestion_service,retrieval_service}.py` | 0.3      |
| `chatbot/session.py`                             | `conversation/domain/session.py`                                                                                                    | 0.3      |
| `chatbot/session_manager.py`                     | `conversation/application/session_service.py`; `SessionRepositoryPort` in step 0.7                                                  | 0.3, 0.7 |
| `chatbot/conversation.py`                        | `conversation/domain/conversation.py`                                                                                               | 0.3      |
| `memory/`                                        | `conversation/domain/memory_policy.py` (buffer, window); summary in `conversation/application`                                      | 0.6      |
| `protocols/protocol.py`, `protocol_factory.py`   | `model_gateway/ports/chat_model.py`, `model_gateway/adapters/factory.py`                                                            | 0.5      |
| `protocols/{ollama,openai,watsonx}_protocol.py`  | `model_gateway/adapters/{ollama,openai,watsonx}_chat_model.py`                                                                      | 0.5      |
| `embeddings/`                                    | `model_gateway/ports/embedding_model.py`, `model_gateway/adapters/ollama_embedding_model.py`                                        | 0.5      |
| `rag/knowledge_space.py`                         | `knowledge/domain/knowledge_space.py`                                                                                               | 0.3      |
| `rag/rag.py`                                     | `knowledge/application/retrieval_service.py`                                                                                        | 0.3      |
| `databases/db.py`                                | `knowledge/ports/vector_store.py`                                                                                                   | 0.4      |
| `databases/qdrant_db.py`                         | `knowledge/adapters/qdrant_vector_store.py`                                                                                         | 0.4      |
| `datasources/data_source.py`                     | `knowledge/domain/source.py`, `knowledge/ports/{source_loader,text_splitter}.py`                                                    | 0.4      |
| `datasources/{pdf,wikipedia}_source.py`          | `knowledge/adapters/{pdf,wikipedia}_source_loader.py`                                                                               | 0.4      |
| `datawaeve/ingestion_service.py`                 | `knowledge/application/ingestion_service.py`                                                                                        | 0.3      |
| `datawaeve/datawaeve_cli.py`, `datawaeve_app.py` | `interfaces/datawaeve/`, then `clients/cli/`                                                                                        | 0.3, 3   |
| `chatterpy_app.py`                               | `interfaces/cli/`, then replaced by the `golem` CLI                                                                                 | 0.3, 3   |
| `chatterpy_gui.py`, `gui/`                       | `interfaces/streamlit/`, removed in step 5                                                                                          | 0.3, 5   |
| `core/config.py`, `core/log.py`                  | `core/` (no import-time settings instance), `bootstrap.py`                                                                          | 0.2      |
| `config.yaml`                                    | project root, path overridable with `CHATTERPY_CONFIG`                                                                              | 0.2      |

## Risks

| Risk                                                                            | Mitigation                                                                                                                                                                                                 |
| ------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Step 0 changes many files at once and breaks behaviour without anyone noticing. | Characterisation tests first (0.1); one sub-step per commit; run the three applications after each.                                                                                                        |
| The tutorial articles refer to today's file paths.                              | Tag a release at each stage: lesson 11 points to v0.2.0, lesson 12 to v0.4.0 (end of step 0), lesson 13 to v0.5.0 (step 1); lessons 14 to 18 will be v0.6.0 to v0.9.0 and v1.0.0, the end of the tutorial. |
| Moving retrieved context out of the history (0.6) changes answers.              | It is the intended fix of known limitation 1; record it in the change log of the requirements.                                                                                                             |
| Qdrant local mode does not support several backend workers.                     | Run one worker until Qdrant server mode is configured (ADR-011).                                                                                                                                           |
| Streamlit must keep working while the backend changes.                          | It calls the same application services as the API, and is covered by the same service tests.                                                                                                               |

## Change Log

| Version | Date       | Change                                                                                                                                                           |
| ------- | ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0.1     | 2026-12-05 | Initial migration plan                                                                                                                                           |
| 0.2     | 2026-12-07 | Tools from the tech stack added to the steps                                                                                                                     |
| 0.3     | 2026-12-07 | Step 0 reaches the domain model too: new sub-step 0.7 (Session aggregate, selection in the interfaces, knowledge space deleted with its session)                 |
| 0.4     | 2026-12-07 | Lessons renumbered: step 0 is lesson 12 (release 0.4.0; 0.3.0 is intermediate), steps 1–5 are lessons 13–18                                                      |
| 0.5     | 2026-12-07 | Step 0.4 done; ports end in `Port`, adapters in `Adapter`; `memory/` moves in 0.6, not 0.3                                                                       |
| 0.6     | 2026-12-07 | Golem alignment: Chat API follows Golem's contract (step 3), shared web client (step 5), new step 6: Knowledge and Identity move to Golem (ADR-014, ADR-015)     |
| 0.7     | 2026-12-11 | Step 0.5 done: Model Gateway ports and adapters, `rag.embedding_api_url`                                                                                         |
| 0.8     | 2026-12-11 | Embeddings through `langchain_ollama` with a dedicated embedding model (`embeddinggemma-2:570m`, 768 dimensions): Ollama no longer embeds with chat models       |
| 0.9     | 2026-12-11 | Step 2 adds a relevance threshold for retrieval (P11, known limitation 12); step 6 closes it with agentic RAG                                                    |
| 1.0     | 2026-12-12 | Step 0.6 done: `Message` and `MemoryPolicy` in Conversation, `ChatMessage` in the Model Gateway, `SummarisingService`; `memory/` removed                         |
| 1.1     | 2026-12-12 | Step 2 adds a token budget for the prompt (P12, known limitation 13)                                                                                             |
| 1.2     | 2026-12-12 | Step 0.7 done: Session aggregate, `SessionRepositoryPort`, selection in the interfaces, knowledge space deleted with its session. Step 0 complete: release 0.4.0 |
| 1.3     | 2026-12-12 | Step 1 done: SQLite persistence through SQLAlchemy and Alembic, `Source` entity, duplicates refused, sources listed                                              |
| 1.4     | 2027-01-01 | Step 1 released as 0.5.0 (lesson 13); the tokenizer is loaded at the first import and cached in `~/.chatterpy/tiktoken`                                          |
| 1.5     | 2027-01-01 | Step 2: relevance threshold for retrieval done (`rag.min_relevance_score`, first half of known limitation 12)                                                    |
| 1.6     | 2027-01-01 | Step 4 split into lesson 16 (registered users) and lesson 17 (authorization and tenancy); step 6 is not a lesson: it happens in the Golem project                |
| 1.7     | 2027-01-01 | Step 5: the web client starts in `clients/web/` of this repository and moves to its own repository later                                                         |
| 1.8     | 2027-01-01 | Step 2: default session name "New chat" (known limitation 7) and `/add` in the chat CLI done                                                                     |
| 1.9     | 2027-01-01 | Step 2: settings of each session done in the domain, the database, the Model Gateway and the CLI; the Streamlit controls and the token budget are still to do    |
| 2.0     | 2027-01-02 | Step 2: a session has all the decoding parameters, not only the temperature (revision `0004`), which the token budget will use                                   |
| 2.1     | 2027-01-02 | Step 2: an existing session keeps its settings also when one is set to its default; `/model <number>` in the CLI                                                 |
| 2.2     | 2027-01-02 | Step 2: settings of each session changed from Streamlit too; the token budget is still to do                                                                     |
