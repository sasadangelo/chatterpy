# Technology Stack — Chatterpy

_Last updated: 2027-01-01_

## Overview

Chatterpy is becoming an API-first conversational platform: a Python backend (FastAPI, LangChain, Qdrant, SQLAlchemy)
used by a React web frontend and by command-line clients. Most of the backend stack is already in the 0.2.0 code; this
document records it, adds the components the [migration plan](architecture-migration.md) needs, and says which step
introduces each one.

## System Profile

| Attribute            | Value                                                                                        |
| -------------------- | -------------------------------------------------------------------------------------------- |
| System type          | REST API with WebSocket chat (Golem's contract), a web client shared with Golem, CLI clients |
| Language             | Python 3.12 (backend, CLI clients; `>=3.11,<3.13`); TypeScript 5 (web frontend)              |
| Architecture pattern | Hexagonal modular monolith, by bounded context ([architecture](architecture/README.md))      |
| Deployment target    | One backend process; local with uv today, Docker Compose from step 3; Ollama native on Mac   |
| Concurrency model    | Synchronous services and endpoints; asynchronous code only if load requires it               |

## Stack Decisions

Versions are the ones locked in `uv.lock` today. A component not yet installed has no version here: it is pinned
when its migration step adds it.

### Backend

| Component             | Choice                                | Version  | Step  | Rationale                                                                                                                                             |
| --------------------- | ------------------------------------- | -------- | ----- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Package manager       | uv                                    | current  | today | Already in use; one lock file, fast installs.                                                                                                         |
| API framework         | FastAPI + Uvicorn                     | 0.128    | 3     | ADR-002. OpenAPI generated from the code, Pydantic validation, dependency injection for the composition root, WebSocket endpoints for chat streaming. |
| Validation, settings  | Pydantic v2, pydantic-settings        | 2.12     | today | Already used for `config.yaml` and `.env`; FastAPI uses the same models for request and response schemas.                                             |
| LLM framework         | LangChain (core, Ollama, OpenAI, IBM) | 1.2      | today | Already used. Confined to Model Gateway and Knowledge adapters (ADR-007), so it can be replaced without touching the domain.                          |
| Vector store          | Qdrant (`qdrant-client`, local mode)  | 1.16     | today | Already used. Server mode, the same adapter with a URL, when the backend runs in Docker or with several workers (ADR-011).                            |
| Document sources      | pypdf, Wikipedia-API                  | 6.5, 0.8 | today | Already used by the PDF and Wikipedia sources.                                                                                                        |
| ORM / data access     | SQLAlchemy 2.x (sync, typed ORM)      | 2.0      | 1     | Repository adapters for SQLite now and PostgreSQL later with the same code (ADR-009). Synchronous, to match the services.                             |
| Database              | SQLite, then PostgreSQL               | —        | 1, 4+ | Roadmap: SQLite for the tutorial and local use; PostgreSQL when multi-user. Driver `psycopg` 3 at that point.                                         |
| Schema migrations     | Alembic                               | 1.x      | 1     | SQLAlchemy's migration tool; the schema changes in steps 2 and 4 must not lose saved sessions.                                                        |
| Password hashing      | pwdlib with Argon2                    | —        | 4     | Argon2 is the current recommendation for password storage; pwdlib is the library FastAPI's documentation uses.                                        |
| Authentication tokens | PyJWT                                 | 2.x      | 4     | Signed, short-lived access tokens. The CLI sends them as a bearer header; the web frontend keeps them in an HttpOnly cookie.                          |
| Logging               | loguru                                | 0.7      | today | Already used through `core/log.py`.                                                                                                                   |
| Background ingestion  | FastAPI background tasks              | —        | 3     | ADR-012: enough for one process. A job queue is not part of the stack yet.                                                                            |
| Transitional UI       | Streamlit                             | 1.52     | today | ADR-003: kept in-process until the web frontend covers it, then removed with its dependency.                                                          |

### Clients

| Component              | Choice                    | Version | Step | Rationale                                                                                                                                                                                                                                               |
| ---------------------- | ------------------------- | ------- | ---- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| CLI framework          | Typer                     | 0.x     | 3    | Type-annotated commands for DataWaeve when it becomes an API client; replaces `argparse`. The chat CLI is replaced by the `golem` CLI (ADR-013).                                                                                                        |
| HTTP client            | httpx                     | 0.28    | 3    | Synchronous client for the RAG API. The same httpx is used by FastAPI's `TestClient`.                                                                                                                                                                   |
| Web frontend           | React + Vite + TypeScript | —       | 5    | In `clients/web/` of this repository first, then in its own repository, shared with Golem (ADR-013). A static single-page app is all the ChatGPT-style UI needs; the backend is already FastAPI, so server-side rendering (Next.js) would duplicate it. |
| UI components, styling | shadcn/ui + Tailwind CSS  | —       | 5    | Accessible components copied into the project, not a runtime dependency; quick to build the sidebar, chat area, composer and settings panel.                                                                                                            |
| Server state           | TanStack Query            | —       | 5    | Caching and refreshing of sessions, messages and source status (polling of ingestion jobs).                                                                                                                                                             |
| Answer streaming       | Browser WebSocket API     | —       | 5    | Golem's chat contract streams over a WebSocket (ADR-013); browsers support it natively, no library needed.                                                                                                                                              |
| Markdown rendering     | react-markdown            | —       | 5    | Model answers are Markdown (lists, code blocks).                                                                                                                                                                                                        |
| Frontend package mgr   | npm                       | —       | 5    | Ships with Node; nothing in the project needs pnpm workspaces.                                                                                                                                                                                          |

### Quality and delivery

| Component         | Choice                                                   | Step  | Rationale                                                                                                                                |
| ----------------- | -------------------------------------------------------- | ----- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Lint and format   | ruff (lint + format)                                     | 0.1   | Replaces black, isort, flake8 and pyupgrade with one tool and one configuration; same 120-character line length.                         |
| Type checking     | mypy (strict on `domain` and `application`)              | today | Already in use; strict mode where the code has no framework types.                                                                       |
| Security          | bandit, detect-secrets                                   | today | Already in pre-commit.                                                                                                                   |
| Architecture rule | import-linter                                            | 0.1   | Enforces the [dependency rules](architecture/layer-map.md#dependency-rules) between contexts and layers in pre-commit.                   |
| Python tests      | pytest, pytest-cov; FastAPI `TestClient`; testcontainers | 0.1   | Unit tests with fakes; API tests in-process; testcontainers for PostgreSQL and Qdrant server when they arrive.                           |
| Frontend tests    | Vitest + Testing Library; Playwright                     | 5     | Component tests with Vitest; Playwright for a few end-to-end flows (ask a question, upload a document).                                  |
| Frontend quality  | ESLint, Prettier, TypeScript `strict`                    | 5     | Prettier already formats the Markdown in pre-commit.                                                                                     |
| Containers        | Docker + Docker Compose                                  | 3     | Backend, Qdrant server, later PostgreSQL and the built frontend. Ollama runs natively on the Mac, because containers cannot use its GPU. |

## Dependencies to Remove

| Dependency                      | Why                                             | Step |
| ------------------------------- | ----------------------------------------------- | ---- |
| `torch`                         | Not imported anywhere; very large install.      | 0.1  |
| `llama_cpp_python`              | Not imported anywhere; needs a native build.    | 0.1  |
| black, isort, flake8, pyupgrade | Replaced by ruff.                               | 0.1  |
| `streamlit`                     | Removed with the Streamlit interface (ADR-003). | 5    |

## Trade-offs

- **Two languages.** The web frontend brings TypeScript, Node and npm into a Python project. Accepted because the
  ChatGPT-style UI needs control over layout and streaming that Python UI frameworks do not give.
- **Synchronous backend.** FastAPI runs synchronous endpoints in a thread pool (40 threads by default), and each
  streaming answer holds one thread while the model writes. Fine for one or a few users; moving to `async` would touch
  every layer and every test, so it is postponed until load requires it.
- **LangChain stays.** It is a large dependency that changes often. Keeping it in adapters limits the cost of its
  upgrades, but does not remove them.
- **Tokens in a cookie for the browser.** Safer against script injection than local storage, but the API must then
  protect state-changing requests against cross-site requests (SameSite cookie, CORS limited to the frontend's
  origin).

## Constraints Applied

- **Existing code (Chatterpy 0.2.0):** everything it already uses is kept unless it is unused (`torch`,
  `llama_cpp_python`) or transitional (Streamlit).
- **Solo developer, tutorial material:** each component arrives in the migration step that needs it, so each lesson
  introduces a few new tools at most; synchronous code where it is enough.
- **Local models on a Mac:** Ollama stays outside Docker to use the GPU; the containers reach it at
  `host.docker.internal`.
- **Local Qdrant allows one process:** the backend is the only process that opens it (ADR-011); with Docker it uses
  Qdrant server.

## Open Questions

- Serve the built frontend from FastAPI (one origin, no CORS) or from its own container (separate deploys)?
- When moving to PostgreSQL, keep Qdrant or store embeddings in PostgreSQL with pgvector, to have one database?
- Is one JWT access token enough, or are refresh tokens needed for long browser sessions?
- Add a CI pipeline (GitHub Actions) running pre-commit and the tests, or keep pre-commit locally only?

## Change Log

| Version | Date       | Change                                                                              |
| ------- | ---------- | ----------------------------------------------------------------------------------- |
| 0.1     | 2026-12-07 | Initial stack decision                                                              |
| 0.2     | 2026-12-07 | WebSocket instead of SSE; chat clients shared with Golem (ADR-013)                  |
| 0.3     | 2027-01-01 | The web frontend starts in `clients/web/` of this repository, then moves to its own |
