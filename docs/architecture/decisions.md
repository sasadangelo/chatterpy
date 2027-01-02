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
- **Decision:** the backend exposes REST endpoints with FastAPI, in the `interfaces/api` inbound adapter. Clients
  contain no domain logic. The chat clients are shared with Golem (ADR-013): the `golem` CLI and a web client in its
  own repository. DataWaeve is a client of the RAG API and lives under `clients/cli`.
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

**Status:** Implemented in migration step 2.

- **Context:** the roadmap adds per-session provider, model, temperature and system prompt, with `config.yaml` as
  defaults.
- **Decision:** the Model Gateway exposes a `ChatModelFactoryPort` that returns a chat model for a provider, a model name
  and the decoding parameters, by name. Each session has its own settings, a copy of the application defaults, and asks the
  factory for its model at every question. The models are created when first used and cached by those values.
  - The available models are described in `config.yaml`: `protocol` is the default one, the optional `models` list adds
    others, each with its URL and parameters. A session stores only the provider, the name and its decoding parameters, so an
    address or a limit has one place, and a wrong name cannot be chosen.
  - A model that is no longer described, or cannot be set up (a missing API key), raises `ModelUnavailableError`, which
    the interfaces show with the invitation to choose another one.
  - The decoding parameters are the same six for every provider (temperature, max tokens, top-k, top-p, repeat penalty,
    context size), with Chatterpy's names. Each adapter translates them and leaves out those its provider does not have,
    which the port names, so an interface can say that they have no effect.
- **Consequences:** changing a session's model needs no restart. The single global chat model disappears. Adding a model
  means editing the file and restarting. Only the default model is created at start, so a mistake in another one shows
  when a session chooses it.

## ADR-007 — The domain has its own message type; LangChain stays in adapters

- **Context:** messages must be persisted with role, content and metadata, and the domain should not depend on a
  framework's classes. Today LangChain message types are used everywhere.
- **Decision:** Conversation defines `Message` (role: user, assistant, context, summary; content; metadata). The Model
  Gateway, which serves Conversation and so cannot depend on it, defines `ChatMessage` (role: system, user, assistant;
  content) in its ports. Conversation's application layer translates `Message` to `ChatMessage` when it builds a
  prompt; the Model Gateway adapters convert `ChatMessage` to and from LangChain messages. LangChain, Qdrant and
  SQLAlchemy are imported only in adapters.
- **Consequences:** two small conversion layers. The domain and application layers can be tested without LangChain,
  and the Model Gateway can be used by any context (or extracted) without knowing Conversation.

## ADR-008 — Answers are streamed over Server-Sent Events

**Status:** Superseded by [ADR-013](#adr-013--the-chat-api-follows-golems-conversation-contract): answers are streamed
over a WebSocket, as in Golem.

- **Context:** both today's interfaces and the target frontend show the answer while it is generated.
- **Decision:** the answering service returns an iterator of text fragments and records the full answer at the end. The
  API exposes it as a Server-Sent Events stream on "send message".
- **Consequences:** the API adapter must handle client disconnection; the partial answer is not recorded if the stream
  is interrupted.

## ADR-009 — Persistence through repository ports: SQLite first, PostgreSQL later

**Status:** Implemented in migration step 1 ([database design](../db-design.md)).

- **Context:** sessions and messages were lost on restart (roadmap step 1).
- **Decision:** each context defines repository ports for its aggregates (`SessionRepositoryPort`,
  `KnowledgeSpaceRepositoryPort`, `SourceRepositoryPort`, later `UserRepositoryPort`). The adapters use SQLAlchemy 2
  (sync) on one SQLite file shared by the contexts; in-memory adapters serve tests.
  - Each context declares its own tables in its adapters, with its own declarative base, so no foreign key crosses
    two contexts: a session knows its knowledge space by UUID only.
  - Alembic migrations (`migrations/`) cover the tables of every context. The composition root upgrades the database
    when a process starts, so the chat, the GUI and DataWaeve never meet an old schema.
  - SQLite runs with foreign keys on and in WAL mode, so several processes can use the file at the same time. Only the
    migrations turn foreign keys off, because SQLite changes a table by dropping the old copy of it.
- **Consequences:** moving to PostgreSQL is a new URL and driver, with the same adapters and migrations, plus a data
  migration. A context extracted into its own service (step 6) takes its tables and its part of the migrations with
  it. Each repository call is its own transaction: operations that span two aggregates (creating or deleting a
  session and its knowledge space) are eventually consistent, as the domain design accepts.

## ADR-010 — Identity is a fourth bounded context; ownership is checked in application services

- **Context:** roadmap steps 4 and 5 add registered users and per-user isolation.
- **Decision:** `identity` owns users, credentials and authentication. The API adapter authenticates each request and
  passes the user ID to the application services, which check ownership of sessions, knowledge spaces and sources.
- **Consequences:** sessions and knowledge spaces gain an owner. Authorization rules are testable without HTTP. The
  context is built to be extracted and reused by Golem
  ([ADR-015](#adr-015--identity-is-self-contained-ready-to-be-extracted-and-reused)).

## ADR-011 — The vector store is a port; the backend is its only user

- **Context:** local Qdrant allows one process at a time, and the knowledge code depends on `QdrantDatabase` directly.
- **Decision:** Knowledge defines a `VectorStorePort` (add chunks, search, delete collection). `QdrantVectorStoreAdapter`
  is one adapter. Only the backend process opens it; DataWaeve goes through the RAG API.
- **Consequences:** the lock conflict disappears. Running the backend with several workers requires Qdrant in server
  mode, which is a configuration of the same adapter. Each chunk records the ID of its source in its payload (since
  step 1), so one document can be removed from a knowledge space without touching the others (step 3).

## ADR-012 — Long ingestions run as background jobs with a status

- **Context:** large PDFs and folders can take minutes to embed, longer than an HTTP request should last.
- **Decision:** "upload documents" and "ingest URL" create a Source with status `pending`, return immediately, and
  process it in a background task that sets `ready` or `failed`. Clients poll or list sources to follow progress.
- **Consequences:** the `sources.status` column of the roadmap is used from the start. The first implementation can use
  FastAPI background tasks; a job queue is not needed yet.
- **Status:** the Source statuses exist since migration step 1, with ingestion still running in the caller's process.
  A process stopped during an ingestion leaves its source pending
  ([known limitation 14](../requirements/README.md#known-limitations)); the background jobs must detect such stale
  runs and mark them failed.

## ADR-013 — The Chat API follows Golem's conversation contract

- **Context:** [Golem](https://github.com/sasadangelo/golem-control-plane) is the agentic platform that will remain at the end of the learning path. Without
  skills, a Golem agent is a chatbot, so Golem does everything Chatterpy does. Golem already has a CLI and will have a
  web client. Two different chat contracts would need two sets of clients.
- **Decision:** Chatterpy exposes the chat part of the Golem Control Plane API, as one agent with the fixed ID
  `chatterpy`:

  - `GET /agents/chatterpy/status`, always `running`;
  - `POST` and `GET /agents/chatterpy/conversations`, `DELETE /agents/chatterpy/conversations/{conversation_id}`;
  - `WS /chat/chatterpy?conversation_id=…`: the client sends the message as text; the server sends one answer fragment
    per frame, then `[DONE]`, or `[ERROR] …` on failure.

  An API conversation is a Session of the domain; the name changes only at the API boundary. Golem owns the contract:
  what Chatterpy needs and Golem lacks (rename a conversation, list its messages, sources cited in an answer) is
  proposed to Golem first, then implemented in both.

- **Consequences:** the `golem` CLI chats with Chatterpy unchanged, and one web client serves both systems. Streaming
  uses a WebSocket instead of Server-Sent Events (ADR-008 superseded). Plain-text frames carry no metadata, so citing
  sources needs a structured event format agreed with Golem. The RAG API stays Chatterpy's own until Knowledge becomes
  a Golem service (ADR-014).

## ADR-014 — Knowledge is designed to become a Golem platform service

- **Context:** Golem has no RAG and will need one. Its agents run in sandboxes with a time to live, so documents cannot
  be stored inside them, and several agents should be able to share a knowledge space.
- **Decision:** Chatterpy's Knowledge context is the RAG that moves to Golem. While it lives in Chatterpy it keeps
  three properties: it does not depend on Conversation (an import-linter contract), knowledge spaces are addressed only
  by ID and record their embedding provider and model, and its RAG API stands on its own. At the end of the roadmap it
  is extracted into a service next to the Golem Control Plane, with Qdrant in server mode: an MCP server for agents
  (search, list sources) and the REST RAG API for clients and DataWaeve.
- **Consequences:** in Golem retrieval becomes agentic: the agent decides when to search and with which query, instead
  of a search before every answer. Isolation between owners (ADR-010) is enforced by the service, because the
  retrieved documents reach agents that can act. The Knowledge features built in Chatterpy (source status, source
  list, citations) are the ones the service needs.

## ADR-015 — Identity is self-contained, ready to be extracted and reused

- **Context:** authentication and authorization are needed by every project: Golem (its Control Plane and the
  knowledge service of ADR-014) will need the same users, login and ownership rules. Writing them again in each project
  duplicates the code where mistakes cost the most.
- **Decision:** `identity` is built in Chatterpy as a package that can leave it unchanged:
  - it imports no other context, and no context imports it: the others know a user only as an owner ID (an
    import-linter contract);
  - its outbound dependencies are its own ports: `UserRepositoryPort` (SQLite adapter, own tables and migrations),
    `PasswordHasherPort` (pwdlib with Argon2), `TokenIssuerPort` and `TokenVerifierPort` (PyJWT); its settings are a
    section of their own;
  - it brings its inbound adapter for FastAPI: a router (register, login, current user) and a dependency that returns
    the authenticated user ID. The Golem Control Plane is a FastAPI service too, so it can mount both as they are;
  - authorization is split: identity answers "who is calling" (and later roles); "only the owner can read or change
    this" stays in each context's application services, which compare the caller with the owner ID they store;
  - tokens are standard JWTs (`sub`, `exp`) checked through `TokenVerifierPort`, so an external identity provider
    (OpenID Connect, for example Keycloak) can later replace the built-in login without changing other contexts.
- **Consequences:** once it works in Chatterpy, `identity` moves to its own repository as an installable package, used
  by Chatterpy and Golem. Ownership checks are domain rules and are not shared; only the way the caller's ID reaches
  them is. FastAPI is imported only by the inbound adapter, never by the identity domain or services.
