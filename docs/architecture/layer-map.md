# Layer Map — Chatterpy

_Part of the [Chatterpy architecture](README.md)._

## Folder Structure

The target structure at the end of the roadmap. The [migration plan](../architecture-migration.md) says which step
creates each part.

```
chatterpy/
├── src/chatterpy/
│   ├── conversation/                  # bounded context: sessions, messages, answers
│   │   ├── domain/                    # Session, Message, SessionSettings, DecodingParameters, MemoryPolicy
│   │   ├── application/               # SessionService, AnsweringService, SummarisingService
│   │   ├── ports/                     # SessionRepositoryPort, RetrievalPort
│   │   └── adapters/                  # SqlAlchemySessionRepositoryAdapter, InMemorySessionRepositoryAdapter
│   ├── knowledge/                     # bounded context: knowledge spaces, sources, retrieval
│   │   ├── domain/                    # KnowledgeSpace, Source, SourceStatus
│   │   ├── application/               # IngestionService, RetrievalService, SourceService
│   │   ├── ports/                     # VectorStorePort, SourceLoaderPort, TextSplitterPort, repository ports
│   │   └── adapters/                  # QdrantVectorStoreAdapter, Pdf/WikipediaSourceLoaderAdapter, SqlAlchemy*
│   ├── model_gateway/                 # bounded context: chat and embedding models
│   │   ├── domain/                    # ChatMessage, ModelSettings
│   │   ├── ports/                     # ChatModelPort (publishes ChatMessage), ChatModelFactoryPort (publishes
│   │   │                              # ModelSettings), EmbeddingModelPort
│   │   └── adapters/                  # LangChainChatModelFactoryAdapter, Ollama/OpenAI/WatsonxChatModelAdapter,
│   │                                  # OllamaEmbeddingModelAdapter
│   ├── identity/                      # bounded context: users and authentication (roadmap step 4)
│   │   ├── domain/                    # User, Credentials
│   │   ├── application/               # RegistrationService, AuthenticationService
│   │   ├── ports/                     # UserRepositoryPort, PasswordHasherPort, TokenIssuerPort
│   │   └── adapters/
│   ├── interfaces/                    # inbound adapters
│   │   ├── api/                       # FastAPI: routers, schemas, WebSocket chat, auth
│   │   └── streamlit/                 # transitional in-process UI (ADR-003)
│   ├── core/                          # config.py (settings model), log.py, database.py (engine)
│   ├── migrations/                    # Alembic migrations of every context's tables, run at start
│   └── bootstrap.py                   # composition root (ADR-005)
├── clients/
│   ├── cli/                           # DataWaeve, HTTP client of the RAG API
│   └── web/                           # web client (React), here until it moves to its own repository
├── tests/
│   ├── unit/                          # domain and application services with fakes
│   ├── integration/                   # adapters against real SQLite, Qdrant, Ollama
│   └── api/                           # HTTP contract tests on the FastAPI app
└── config.yaml                        # application defaults
```

The `golem` CLI is not in this repository; the web client starts in `clients/web/` and moves to its own repository
when Golem uses it. Both are shared with Golem
([ADR-013](decisions.md#adr-013--the-chat-api-follows-golems-conversation-contract)).

## Layer Responsibilities

| Layer / Folder          | Responsibility                                                                                                  | May import                                                           |
| ----------------------- | --------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| `<context>/domain`      | Entities, value objects and invariants of one context. Pure Python.                                             | Standard library only                                                |
| `<context>/ports`       | Interfaces (Protocols or ABCs) the context needs from the outside world, and those it offers to other contexts. | Own `domain`                                                         |
| `<context>/application` | Use cases: orchestrate domain objects and ports, check ownership, define transactions.                          | Own `domain` and `ports`; other contexts' `ports`                    |
| `<context>/adapters`    | Implement ports with real technology: SQLite, Qdrant, LangChain, Wikipedia, HTTP.                               | Own `ports` and `domain`; third-party libraries                      |
| `interfaces/api`        | HTTP: request validation, authentication, mapping to application services, WebSocket chat, error handling.      | Application services; FastAPI; Pydantic                              |
| `interfaces/streamlit`  | Transitional UI calling application services in-process.                                                        | Application services; Streamlit                                      |
| `core`                  | Settings model and logging setup.                                                                               | Third-party libraries                                                |
| `bootstrap.py`          | Reads configuration, builds adapters and services, hands them to the interfaces.                                | Everything                                                           |
| `clients/*`             | Separate programs that talk to the API over HTTP.                                                               | Nothing from `src/chatterpy` except shared API schemas, if published |

## Ports per Context

A port's name ends in `Port`; an adapter's name ends in `Adapter` and starts with the technology it uses, so
`QdrantVectorStoreAdapter` implements `VectorStorePort`.

| Used by      | Port                                    | Direction | Implemented by                                                           |
| ------------ | --------------------------------------- | --------- | ------------------------------------------------------------------------ |
| conversation | `SessionRepositoryPort`                 | Outbound  | `SqlAlchemySessionRepositoryAdapter`; `InMemorySessionRepositoryAdapter` |
| conversation | `RetrievalPort`                         | Outbound  | `knowledge.application.RetrievalService`                                 |
| conversation | `ChatModelFactoryPort`                  | Outbound  | `LangChainChatModelFactoryAdapter`; fake (tests)                         |
| knowledge    | `VectorStorePort`                       | Outbound  | `QdrantVectorStoreAdapter` (local or server); in-memory fake (tests)     |
| knowledge    | `SourceLoaderPort`                      | Outbound  | `PdfSourceLoaderAdapter`, `WikipediaSourceLoaderAdapter`                 |
| knowledge    | `TextSplitterPort`                      | Outbound  | `TokenTextSplitterAdapter`                                               |
| knowledge    | `KnowledgeSpaceRepositoryPort`          | Outbound  | `SqlAlchemyKnowledgeSpaceRepositoryAdapter`; in-memory (tests)           |
| knowledge    | `SourceRepositoryPort`                  | Outbound  | `SqlAlchemySourceRepositoryAdapter`; in-memory (tests)                   |
| knowledge    | `EmbeddingModelPort`                    | Outbound  | `OllamaEmbeddingModelAdapter`                                            |
| identity     | `UserRepositoryPort`                    | Outbound  | SQLite adapter; in-memory (tests)                                        |
| identity     | `PasswordHasherPort`, `TokenIssuerPort` | Outbound  | Library adapters                                                         |

## Dependency Rules

1. `domain` imports nothing outside the standard library and its own package.
2. `application` never imports `adapters`, `interfaces`, `core.config` or third-party frameworks.
3. A context uses another context only through that context's `ports` or application services, never its `domain`
   internals or `adapters`.
4. Only `adapters` import LangChain, Qdrant, SQLAlchemy/sqlite3, Wikipedia-API or pypdf.
5. Only `bootstrap.py` builds concrete adapters, with one exception: `LangChainChatModelFactoryAdapter`, which
   `bootstrap.py` builds, creates the chat model adapters while the application runs, when a session first needs them
   ([ADR-006](decisions.md#adr-006--chat-models-are-created-per-session-settings)).
6. `clients/` never import backend code.
7. `identity` imports no other context and no context imports it: the others know a user only by an owner ID
   ([ADR-015](decisions.md#adr-015--identity-is-self-contained-ready-to-be-extracted-and-reused)).
8. Only `bootstrap.py` runs the database migrations; `migrations` imports the table declarations of each context's
   adapters, and no context imports `migrations`
   ([ADR-009](decisions.md#adr-009--persistence-through-repository-ports-sqlite-first-postgresql-later)).

The `import-linter` contracts of `pyproject.toml` (17 today, run in pre-commit) check rules 3, 4 and 8, and part of
rules 1 and 2: the layers of each context, and no LangChain, Qdrant, SQLAlchemy or Alembic outside the adapters. Rule 5
(no interface builds an adapter), the rest of rules 1 and 2, and rules 6 and 7, which wait for `clients/` and
`identity`, are not checked yet.

## Request Flow: Send a Message

```mermaid
sequenceDiagram
    autonumber
    participant Web as Web client
    participant API as interfaces/api
    participant Ans as AnsweringService
    participant Repo as SessionRepositoryPort
    participant Ret as RetrievalService
    participant Fac as ChatModelFactoryPort

    Web->>API: WS /chat/chatterpy?conversation_id={id}: text (token)
    API->>API: authenticate user
    API->>Ans: ask(user, session id, text)
    Ans->>Repo: load session
    Ans->>Ans: check owner
    Ans->>Fac: chat model for the session's settings
    Fac-->>Ans: model
    opt RAG enabled for the session
        Ans->>Ret: retrieve(knowledge space, text)
        Ret-->>Ans: chunks
    end
    loop answer fragments
        Ans-->>API: fragment
        API-->>Web: text frame
    end
    Ans->>Repo: save question and answer
    API-->>Web: [DONE]
```
