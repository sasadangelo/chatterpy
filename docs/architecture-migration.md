# Migration Plan — Chatterpy to the Target Architecture

_Last updated: 2026-12-07_

## Overview

This plan moves Chatterpy from its current layout (version 0.2.0) to the [target architecture](architecture/README.md):
a hexagonal backend organised by bounded context, exposing an HTTP API used by a new web frontend and by command-line
clients. It is split into small steps. After each step the application works, the tests pass, and the change can be
explained in one lesson of the [roadmap](ROADMAP.md).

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

## Steps at a Glance

```mermaid
flowchart LR
    S0["Step 0<br/>Restructure<br/>(no new features)<br/>Lessons 16-17"] --> S1["Step 1<br/>SQLite persistence<br/>Lesson 18"]
    S1 --> S2["Step 2<br/>Per-session settings<br/>Lesson 19"]
    S2 --> S3["Step 3<br/>FastAPI backend<br/>Lesson 20"]
    S3 --> S4["Step 4<br/>Identity and ownership<br/>Lessons 21-22"]
    S4 --> S5["Step 5<br/>Web frontend,<br/>Streamlit removed<br/>Lesson 23"]
```

## Step 0 — Restructure without changing behaviour (Lessons 16–17)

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
- `memory/`, `protocols/`, `embeddings/`, `databases/` and `datasources/` stay in place until 0.4–0.6 move them.

**Done when:** `ChatBOT` no longer exists, and `conversation` imports from `knowledge` only through a `RetrievalPort`.

### 0.4 — Knowledge ports

- `knowledge/ports/vector_store.py`: `VectorStore` with create collection, add chunks, search and close.
  `QdrantDatabase` becomes `adapters/qdrant_vector_store.py`, keeping the shared client logic.
- `knowledge/ports/source_loader.py`: today's `Source`, moved; PDF and Wikipedia loaders move to `adapters/`.
- In-memory `VectorStore` for tests; unit tests for ingestion and retrieval.

**Done when:** `knowledge/application` imports no Qdrant or LangChain module.

### 0.5 — Model Gateway ports and the embeddings URL

- `model_gateway/ports/`: `ChatModel` (invoke, stream) and `EmbeddingModel`, from today's `LLMProtocol` and
  `EmbeddingProtocol`; providers move to `adapters/`.
- Add an embedding URL setting (`rag.embedding_api_url`, defaulting to the Ollama URL) and use it instead of
  `protocol.api_url`.

**Done when:** embeddings work with `protocol.name: openai` and a local Ollama for embeddings.

### 0.6 — Domain messages

- Define `conversation/domain/message.py` with roles user, assistant, context and summary; convert to LangChain
  messages in the Model Gateway adapters.
- Keep retrieved context out of the stored history: pass it to the model for the current question only (fixes
  [known limitation 1](requirements/README.md#known-limitations)).

**Done when:** `conversation/domain` and `conversation/application` import no LangChain module; the requirements' known
limitation 1 is closed.

### 0.7 — Session aggregate; the selected session moves to the interfaces

- `Session` becomes the aggregate root: it owns its name rule (`name_from_first_message`, `rename`) and its
  Conversation.
- `conversation/ports/session_repository.py`: `SessionRepository` (add, get, list, delete), with an in-memory adapter.
  `SessionManager` disappears: its list of sessions becomes the repository, its "current session" moves to the
  interfaces.
- `SessionService` takes a session ID in every operation; "switch" is removed. The chat CLI keeps the selected session
  in a variable, Streamlit in its session state. Each interface creates a session when the list is empty.
- Deleting a session also deletes its knowledge space and its vector store collection (fixes
  [known limitation 4](requirements/README.md#known-limitations)).

**Done when:** no service holds a current session; the application services match the
[domain design](domain-design/README.md) except for ownership; step 1 only has to add SQLite adapters.

## Step 1 — SQLite persistence (Lesson 18)

- SQLite adapters (SQLAlchemy 2, schema managed by Alembic) for `SessionRepository`, from step 0.7, and for the new
  `KnowledgeSpaceRepository` and `SourceRepository`.
- Persist sessions, messages, knowledge spaces and source metadata; restore them at start.
- Record each ingested source with type, name, URI and status, so a session's documents can be listed, and duplicate
  ingestion can be detected (known limitations 5 and 6).

**Done when:** sessions and their documents survive a restart; integration tests run against a temporary SQLite file.

## Step 2 — Per-session settings (Lesson 19)

- `SessionSettings` value object: provider, model, temperature, system prompt, RAG enabled. `config.yaml` provides the
  defaults.
- `ChatModelFactory` returns a chat model for the session's settings, cached by settings.
- CLI commands and Streamlit controls to read and change a session's settings.

**Done when:** two sessions can use two different models in the same run.

## Step 3 — FastAPI backend (Lesson 20)

- `interfaces/api/`: Chat API (list, create, rename, delete sessions; list messages; send message with SSE streaming)
  and RAG API (knowledge spaces, upload documents, ingest URLs, list and delete sources). Designed first with
  `/api-design`.
- Ingestion as background jobs with source status `pending`, `ready`, `failed` (ADR-012).
- `clients/cli/`: the chat CLI and DataWaeve rewritten as HTTP clients with Typer and httpx. DataWaeve no longer opens Qdrant, which removes
  known limitations 2 and 3.
- Streamlit stays in-process (ADR-003).
- Docker Compose for the backend and Qdrant server; Ollama stays native on the host.

**Done when:** every feature of the CLI and DataWaeve works through the API, and API contract tests pass.

## Step 4 — Identity and ownership (Lessons 21–22)

- `identity` context: registration, login, password hashing (pwdlib, Argon2), token issuing (PyJWT).
- Sessions, knowledge spaces and sources get an owner; application services check it on every operation.
- The API requires authentication; the CLI clients log in.

**Done when:** a user cannot see or change another user's sessions, knowledge spaces or sources, as shown by unit
tests on the services and API tests.

## Step 5 — Web frontend; Streamlit removed (Lesson 23)

- `clients/web/`: ChatGPT-style frontend with session sidebar, chat area with streaming, composer, settings panel and
  knowledge management page, in React, Vite and TypeScript ([tech stack](tech-stack.md)).
- When it covers every Streamlit feature, delete `interfaces/streamlit/` and the Streamlit dependency.

**Done when:** all user job stories in the [requirements](requirements/job-stories.md) are possible from the web
frontend.

## File Mapping

Where today's code ends up. Paths on the right are under `src/chatterpy/` unless they start with `clients/`.

| Today (`src/`)                                   | Target                                                                                                                              | Step   |
| ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------- | ------ |
| `chatbot/chatbot.py`                             | `conversation/application/{session_service,answering_service}.py`, `knowledge/application/{ingestion_service,retrieval_service}.py` | 0.3    |
| `chatbot/session.py`                             | `conversation/domain/session.py`                                                                                                    | 0.3    |
| `chatbot/session_manager.py`                     | `conversation/application/session_service.py`; `SessionRepository` in step 1                                                        | 0.3, 1 |
| `chatbot/conversation.py`                        | `conversation/domain/conversation.py`                                                                                               | 0.3    |
| `memory/`                                        | `conversation/domain/memory_policy.py` (buffer, window); summary in `conversation/application`                                      | 0.3    |
| `protocols/protocol.py`, `protocol_factory.py`   | `model_gateway/ports/chat_model.py`, `model_gateway/adapters/factory.py`                                                            | 0.5    |
| `protocols/{ollama,openai,watsonx}_protocol.py`  | `model_gateway/adapters/{ollama,openai,watsonx}.py`                                                                                 | 0.5    |
| `embeddings/`                                    | `model_gateway/ports/embedding_model.py`, `model_gateway/adapters/ollama_embeddings.py`                                             | 0.5    |
| `rag/knowledge_space.py`                         | `knowledge/domain/knowledge_space.py`                                                                                               | 0.3    |
| `rag/rag.py`                                     | `knowledge/application/retrieval_service.py`                                                                                        | 0.3    |
| `databases/db.py`                                | `knowledge/ports/vector_store.py`                                                                                                   | 0.4    |
| `databases/qdrant_db.py`                         | `knowledge/adapters/qdrant_vector_store.py`                                                                                         | 0.4    |
| `datasources/data_source.py`                     | `knowledge/ports/source_loader.py`                                                                                                  | 0.4    |
| `datasources/{pdf,wikipedia}_source.py`          | `knowledge/adapters/{pdf_loader,wikipedia_loader}.py`                                                                               | 0.4    |
| `datawaeve/ingestion_service.py`                 | `knowledge/application/ingestion_service.py`                                                                                        | 0.3    |
| `datawaeve/datawaeve_cli.py`, `datawaeve_app.py` | `interfaces/datawaeve/`, then `clients/cli/`                                                                                        | 0.3, 3 |
| `chatterpy_app.py`                               | `interfaces/cli/`, then `clients/cli/`                                                                                              | 0.3, 3 |
| `chatterpy_gui.py`, `gui/`                       | `interfaces/streamlit/`, removed in step 5                                                                                          | 0.3, 5 |
| `core/config.py`, `core/log.py`                  | `core/` (no import-time settings instance), `bootstrap.py`                                                                          | 0.2    |
| `config.yaml`                                    | project root, path overridable with `CHATTERPY_CONFIG`                                                                              | 0.2    |

## Risks

| Risk                                                                            | Mitigation                                                                                           |
| ------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| Step 0 changes many files at once and breaks behaviour without anyone noticing. | Characterisation tests first (0.1); one sub-step per commit; run the three applications after each.  |
| The tutorial articles refer to today's file paths.                              | Tag a release at each stage: lessons 11–13 point to v0.2.0, 14–16 to v0.3.0 (0.1–0.3), 17 to v0.4.0. |
| Moving retrieved context out of the history (0.6) changes answers.              | It is the intended fix of known limitation 1; record it in the change log of the requirements.       |
| Qdrant local mode does not support several backend workers.                     | Run one worker until Qdrant server mode is configured (ADR-011).                                     |
| Streamlit must keep working while the backend changes.                          | It calls the same application services as the API, and is covered by the same service tests.         |

## Change Log

| Version | Date       | Change                                                                                                                                           |
| ------- | ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| 0.1     | 2026-12-05 | Initial migration plan                                                                                                                           |
| 0.2     | 2026-12-07 | Tools from the tech stack added to the steps                                                                                                     |
| 0.3     | 2026-12-07 | Step 0 reaches the domain model too: new sub-step 0.7 (Session aggregate, selection in the interfaces, knowledge space deleted with its session) |
| 0.4     | 2026-12-07 | Lessons renumbered: step 0 is lessons 16–17 (releases 0.3.0 and 0.4.0), steps 1–5 are lessons 18–23                                              |
