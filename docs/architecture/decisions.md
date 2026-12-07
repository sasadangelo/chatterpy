# Architecture Decisions — Chatterpy

_Part of the [Chatterpy architecture](README.md)._

Each decision records the context, the choice and its consequences. Status is **Accepted** unless noted.

## ADR-001 — Hexagonal modular monolith, organised by bounded context

- **Context:** the backend will be reached by several clients, and its infrastructure (database, vector store, model
  providers) is expected to change. One developer maintains it.
- **Decision:** one deployable backend. Inside it, one package per bounded context, each split into `domain`,
  `application`, `ports` and `adapters`. Contexts talk to each other only through their application services or ports.
- **Consequences:** boundaries are logical, enforced by import rules ([layer map](layer-map.md#dependency-rules)), not by
  the network. Any context could later become a separate service, but that is not a goal.

## ADR-002 — API-first backend; every client uses the HTTP API

- **Context:** the roadmap introduces a Chat API and a RAG API, a new web frontend, and turns the CLI and DataWaeve into
  clients.
- **Decision:** the backend exposes REST endpoints with FastAPI, in the `interfaces/api` inbound adapter. The web
  frontend, the chat CLI and DataWaeve are clients of that API and live under `clients/`. They contain no domain logic.
- **Consequences:** chat logic and ingestion are written once. Clients can be rewritten freely. The API contract becomes
  the main compatibility surface and is designed with `/api-design`.

## ADR-003 — Streamlit is transitional and will be replaced, not migrated

- **Context:** the target UI is ChatGPT-style (session sidebar, chat area, composer, settings, knowledge page), which
  Streamlit cannot provide well.
- **Decision:** Streamlit stays as an in-process inbound adapter (`interfaces/streamlit`) calling the application
  services directly, until the new web frontend covers its features. It is then removed. It is not converted into an
  API client.
- **Consequences:** no work is spent on a UI that will be discarded; Streamlit keeps working during the migration.

## ADR-004 — The backend is stateless; the current session belongs to the client

- **Context:** today `SessionManager` remembers the current session. An API serving many users and browser tabs cannot
  hold that state.
- **Decision:** every request names its session explicitly. "Current session" is client state (the selected item in the
  web sidebar, a variable in the CLI). The backend keeps a user's sessions, not a selection.
- **Consequences:** the Workspace aggregate disappears from the backend; Session becomes an aggregate root. The rule
  "at least one session" becomes a client behaviour (create one if the list is empty). The domain design must be updated.

## ADR-005 — One composition root; no global configuration in the contexts

- **Context:** `chatterpy_config` is loaded at import time and read by 18 modules, which build their own dependencies.
  This makes testing hard and forces starting from `src/`.
- **Decision:** `bootstrap.py` is the only module that reads configuration and wires concrete adapters into services.
  Services receive their dependencies through constructors. The configuration file path comes from an environment
  variable, with a default relative to the project, not to the current directory.
- **Consequences:** tests build services with fakes. FastAPI dependencies (`Depends`) obtain services from the
  composition root. Domain and application code never import `core.config`.

## ADR-006 — Chat models are created per session settings

- **Context:** the roadmap adds per-session provider, model, temperature and system prompt, with `config.yaml` as
  defaults.
- **Decision:** the Model Gateway exposes a `ChatModelFactoryPort` that returns a chat model for given model settings.
  Conversation resolves the session's settings (session values over application defaults) and asks the factory.
  Instances can be cached by settings.
- **Consequences:** changing a session's model needs no restart. The single global chat model of today disappears.

## ADR-007 — The domain has its own message type; LangChain stays in adapters

- **Context:** messages must be persisted with role, content and metadata, and the domain should not depend on a
  framework's classes. Today LangChain message types are used everywhere.
- **Decision:** Conversation defines `Message` (role: user, assistant, context, summary; content; metadata). The Model
  Gateway adapters convert to and from LangChain messages. LangChain, Qdrant and SQLAlchemy are imported only in
  adapters.
- **Consequences:** a small conversion layer. The domain and application layers can be tested without LangChain.

## ADR-008 — Answers are streamed over Server-Sent Events

- **Context:** both today's interfaces and the target frontend show the answer while it is generated.
- **Decision:** the answering service returns an iterator of text fragments and records the full answer at the end. The
  API exposes it as a Server-Sent Events stream on "send message".
- **Consequences:** the API adapter must handle client disconnection; the partial answer is not recorded if the stream
  is interrupted.

## ADR-009 — Persistence through repository ports: SQLite first, PostgreSQL later

- **Context:** sessions and messages are lost on restart (roadmap step 1).
- **Decision:** each context defines repository ports for its aggregates (`SessionRepositoryPort`,
  `KnowledgeSpaceRepositoryPort`, `SourceRepositoryPort`, later `UserRepositoryPort`). The first adapter uses SQLite; an in-memory
  adapter serves tests.
- **Consequences:** moving to PostgreSQL is a new adapter plus a data migration. Schema design follows with `/db-design`.

## ADR-010 — Identity is a fourth bounded context; ownership is checked in application services

- **Context:** roadmap steps 4 and 5 add registered users and per-user isolation.
- **Decision:** `identity` owns users, credentials and authentication. The API adapter authenticates each request and
  passes the user ID to the application services, which check ownership of sessions, knowledge spaces and sources.
- **Consequences:** sessions and knowledge spaces gain an owner. Authorization rules are testable without HTTP.

## ADR-011 — The vector store is a port; the backend is its only user

- **Context:** local Qdrant allows one process at a time, and the knowledge code depends on `QdrantDatabase` directly.
- **Decision:** Knowledge defines a `VectorStorePort` (add chunks, search, delete collection). `QdrantVectorStoreAdapter`
  is one adapter. Only the backend process opens it; DataWaeve goes through the RAG API.
- **Consequences:** the lock conflict disappears. Running the backend with several workers requires Qdrant in server
  mode, which is a configuration of the same adapter.

## ADR-012 — Long ingestions run as background jobs with a status

- **Context:** large PDFs and folders can take minutes to embed, longer than an HTTP request should last.
- **Decision:** "upload documents" and "ingest URL" create a Source with status `pending`, return immediately, and
  process it in a background task that sets `ready` or `failed`. Clients poll or list sources to follow progress.
- **Consequences:** the `sources.status` column of the roadmap is used from the start. The first implementation can use
  FastAPI background tasks; a job queue is not needed yet.
