# Layer Map — Chatterpy

_Part of the [Chatterpy architecture](README.md)._

## Folder Structure

The target structure at the end of the roadmap. The [migration plan](../architecture-migration.md) says which step
creates each part.

```
chatterpy/
├── src/chatterpy/
│   ├── conversation/                  # bounded context: sessions, messages, answers
│   │   ├── domain/                    # Session, Message, SessionName, SessionSettings, MemoryPolicy
│   │   ├── application/               # SessionService, AnsweringService
│   │   ├── ports/                     # SessionRepository, RetrievalPort
│   │   └── adapters/                  # sqlite_session_repository, in_memory_session_repository
│   ├── knowledge/                     # bounded context: knowledge spaces, sources, retrieval
│   │   ├── domain/                    # KnowledgeSpace, Source, SourceStatus, Chunk
│   │   ├── application/               # IngestionService, RetrievalService, SourceService
│   │   ├── ports/                     # VectorStore, SourceLoader, KnowledgeSpaceRepository, SourceRepository
│   │   └── adapters/                  # qdrant_vector_store, pdf_loader, wikipedia_loader, sqlite repositories
│   ├── model_gateway/                 # bounded context: chat and embedding models
│   │   ├── ports/                     # ChatModel, ChatModelFactory, EmbeddingModel
│   │   └── adapters/                  # ollama, openai, watsonx, ollama_embeddings
│   ├── identity/                      # bounded context: users and authentication (roadmap step 4)
│   │   ├── domain/                    # User, Credentials
│   │   ├── application/               # RegistrationService, AuthenticationService
│   │   ├── ports/                     # UserRepository, PasswordHasher, TokenIssuer
│   │   └── adapters/
│   ├── interfaces/                    # inbound adapters
│   │   ├── api/                       # FastAPI: routers, schemas, SSE streaming, auth dependencies
│   │   └── streamlit/                 # transitional in-process UI (ADR-003)
│   ├── core/                          # config.py (settings model), log.py
│   └── bootstrap.py                   # composition root (ADR-005)
├── clients/
│   ├── cli/                           # chat CLI and DataWaeve, HTTP clients of the API
│   └── web/                           # ChatGPT-style frontend (technology chosen with /framework)
├── tests/
│   ├── unit/                          # domain and application services with fakes
│   ├── integration/                   # adapters against real SQLite, Qdrant, Ollama
│   └── api/                           # HTTP contract tests on the FastAPI app
└── config.yaml                        # application defaults
```

## Layer Responsibilities

| Layer / Folder          | Responsibility                                                                                                  | May import                                                           |
| ----------------------- | --------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| `<context>/domain`      | Entities, value objects and invariants of one context. Pure Python.                                             | Standard library only                                                |
| `<context>/ports`       | Interfaces (Protocols or ABCs) the context needs from the outside world, and those it offers to other contexts. | Own `domain`                                                         |
| `<context>/application` | Use cases: orchestrate domain objects and ports, check ownership, define transactions.                          | Own `domain` and `ports`; other contexts' `ports`                    |
| `<context>/adapters`    | Implement ports with real technology: SQLite, Qdrant, LangChain, Wikipedia, HTTP.                               | Own `ports` and `domain`; third-party libraries                      |
| `interfaces/api`        | HTTP: request validation, authentication, mapping to application services, SSE, error handling.                 | Application services; FastAPI; Pydantic                              |
| `interfaces/streamlit`  | Transitional UI calling application services in-process.                                                        | Application services; Streamlit                                      |
| `core`                  | Settings model and logging setup.                                                                               | Third-party libraries                                                |
| `bootstrap.py`          | Reads configuration, builds adapters and services, hands them to the interfaces.                                | Everything                                                           |
| `clients/*`             | Separate programs that talk to the API over HTTP.                                                               | Nothing from `src/chatterpy` except shared API schemas, if published |

## Ports per Context

| Used by      | Port                            | Direction | Implemented by                              |
| ------------ | ------------------------------- | --------- | ------------------------------------------- |
| conversation | `SessionRepository`             | Outbound  | SQLite; in-memory (tests)                   |
| conversation | `RetrievalPort`                 | Outbound  | `knowledge.application.RetrievalService`    |
| conversation | `ChatModelFactory`              | Outbound  | `model_gateway` adapters                    |
| knowledge    | `VectorStore`                   | Outbound  | Qdrant (local or server); in-memory (tests) |
| knowledge    | `SourceLoader`                  | Outbound  | PDF loader, Wikipedia loader                |
| knowledge    | `KnowledgeSpaceRepository`      | Outbound  | SQLite; in-memory (tests)                   |
| knowledge    | `SourceRepository`              | Outbound  | SQLite; in-memory (tests)                   |
| knowledge    | `EmbeddingModel`                | Outbound  | `model_gateway` Ollama embeddings adapter   |
| identity     | `UserRepository`                | Outbound  | SQLite; in-memory (tests)                   |
| identity     | `PasswordHasher`, `TokenIssuer` | Outbound  | Library adapters                            |

## Dependency Rules

1. `domain` imports nothing outside the standard library and its own package.
2. `application` never imports `adapters`, `interfaces`, `core.config` or third-party frameworks.
3. A context uses another context only through that context's `ports` or application services, never its `domain`
   internals or `adapters`.
4. Only `adapters` import LangChain, Qdrant, SQLAlchemy/sqlite3, Wikipedia-API or pypdf.
5. Only `bootstrap.py` builds concrete adapters.
6. `clients/` never import backend code.

These rules can be checked automatically with `import-linter` contracts in the pre-commit configuration.

## Request Flow: Send a Message

```mermaid
sequenceDiagram
    autonumber
    participant Web as Web frontend
    participant API as interfaces/api
    participant Ans as AnsweringService
    participant Repo as SessionRepository
    participant Ret as RetrievalService
    participant Fac as ChatModelFactory

    Web->>API: POST /sessions/{id}/messages (token)
    API->>API: authenticate user
    API->>Ans: ask(user, session id, text)
    Ans->>Repo: load session
    Ans->>Ans: check owner, resolve settings
    opt RAG enabled for the session
        Ans->>Ret: retrieve(knowledge space, text)
        Ret-->>Ans: chunks
    end
    Ans->>Fac: chat model for settings
    Fac-->>Ans: model
    loop answer fragments
        Ans-->>API: fragment
        API-->>Web: SSE event
    end
    Ans->>Repo: save question and answer
    API-->>Web: SSE end
```
