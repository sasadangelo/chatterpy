# Architecture — Chatterpy

_Last updated: 2027-01-02_

## Overview

Chatterpy is evolving from a local tutorial chatbot into a multi-user conversational platform: a backend that exposes
a Chat API and a RAG API, used by a ChatGPT-style web frontend and by command-line clients. This document defines the
target architecture of that platform. How to get there from today's code is in the
[migration plan](../architecture-migration.md).

Chatterpy is also the step toward [Golem](https://github.com/sasadangelo/golem-control-plane), the agentic platform that remains at the end: its Chat API follows
Golem's conversation contract, so the two share their clients (ADR-013), its Knowledge context is designed to
become Golem's RAG service (ADR-014), and its Identity context to be extracted as a package that Golem and other
projects reuse (ADR-015).

## Requirements Summary

| Requirement       | Value                                                                                                            |
| ----------------- | ---------------------------------------------------------------------------------------------------------------- |
| Team size         | Solo developer; the code is also the material of a tutorial series, so each step must be explainable on its own  |
| Expected scale    | Personal use today; multi-user with registered users and per-user isolation by the end of the roadmap            |
| Deployment model  | One backend process (modular monolith) plus a separate web frontend; microservices are not planned               |
| Testability       | Important: application services testable with fake models, fake vector store and in-memory repositories          |
| Domain complexity | Moderate: 3 bounded contexts (4 with Identity), few aggregates, invariants on sessions and knowledge spaces      |
| Inputs            | [Requirements](../requirements/README.md), [domain design](../domain-design/README.md), [roadmap](../ROADMAP.md) |

## Decision

**Pattern:** `hexagonal` (ports and adapters), as a modular monolith.
**Organisation:** by component, one package per bounded context: `conversation`, `knowledge`, `model_gateway`, and
later `identity`.

The backend is API-first and stateless. Every client (web frontend, CLI, DataWaeve) uses the same HTTP API. Streamlit is
a transitional interface and is removed when the new frontend is ready.

## Rationale

The roadmap turns Chatterpy into a set of APIs with several clients, so the interfaces must be interchangeable: the API
is just one more inbound adapter, calling the same application services that the CLI and Streamlit call in-process
today. The outbound dependencies are all expected to change (SQLite to PostgreSQL, local Qdrant to Qdrant server, new
model providers), which is exactly what ports isolate. Organising by bounded context keeps each context's language and
code together and matches how the API is split (Chat API for Conversation, RAG API for Knowledge). A modular monolith
fits a solo developer: one deployable backend, with boundaries enforced by packages and import rules rather than by
network calls. The code already has the seeds of this design (`LLMProtocol`, `Source`, memory strategies), so the
migration extends it rather than replacing it.

## Consequences

**Positive:**

- New interfaces (web frontend, API clients) and new infrastructure (PostgreSQL, Qdrant server, providers) are added as
  adapters, without touching application services.
- Application services can be tested without Ollama, Qdrant, SQLite or the network.
- The single backend process owns the vector store, which removes today's Qdrant lock conflict with DataWaeve.
- Each migration step is small and maps to one lesson of the roadmap.

**Trade-offs:**

- More files and indirection than today's flat layout: ports, adapters and a composition root.
- The domain no longer uses LangChain types directly: Conversation translates its messages into the Model Gateway's
  chat messages, which the Model Gateway's adapters convert to LangChain's.
- Moving the "current session" to the client changes the domain model: the Workspace aggregate disappears from the
  backend (see [ADR-004](decisions.md#adr-004--the-backend-is-stateless-the-current-session-belongs-to-the-client)).
- Until the new frontend exists, Streamlit runs in-process next to the API and must be kept working.

## System Context

```mermaid
flowchart LR
    subgraph Clients
        WEB["Web client<br/>(shared with Golem)"]
        CLI["golem CLI"]
        DW["DataWaeve CLI"]
        ST["Streamlit<br/>(transitional)"]
    end

    subgraph Backend["Chatterpy backend (one process)"]
        API["API adapter<br/>FastAPI, WebSocket, auth"]
        CONV[conversation]
        KNOW[knowledge]
        GATE[model_gateway]
        IDEN[identity]
    end

    subgraph Infrastructure
        DB[("SQLite, later PostgreSQL")]
        VS[("Qdrant")]
        LLM["Ollama / OpenAI / WatsonX"]
        WIKI[Wikipedia]
    end

    WEB -->|HTTPS, WebSocket| API
    CLI -->|HTTPS, WebSocket| API
    DW -->|HTTPS| API
    ST -.->|in-process| CONV
    ST -.->|in-process| KNOW
    API --> CONV
    API --> KNOW
    API --> IDEN
    CONV --> KNOW
    CONV --> GATE
    KNOW --> GATE
    CONV --> DB
    KNOW --> DB
    IDEN --> DB
    KNOW --> VS
    KNOW --> WIKI
    GATE --> LLM
```

## Contents

| Document                                       | What it contains                                                   |
| ---------------------------------------------- | ------------------------------------------------------------------ |
| [Decisions](decisions.md)                      | The architecture decision records (ADR-001 to ADR-015)             |
| [Layer map](layer-map.md)                      | Folder structure, layer responsibilities, ports, dependency rules  |
| [Migration plan](../architecture-migration.md) | From today's code to this architecture, step by step               |
| [Tech stack](../tech-stack.md)                 | The libraries and tools of each layer, and the step that adds them |

## Impact on the Domain Design

This architecture changed two points of the [domain design](../domain-design/README.md), applied in its version 0.2:

- The Workspace aggregate leaves the backend; Session becomes an aggregate root, owned by a User (ADR-004, ADR-010).
- Messages become a domain value object of their own instead of LangChain types (ADR-007); with migration step 0.6
  the Model Gateway gets its own ChatMessage, so that it depends on no other context (domain design version 0.5).
- With persistence (ADR-009) and ingestion statuses (ADR-012), Source becomes an entity of the KnowledgeSpace
  aggregate, with its own status and its chunks identified by its ID (domain design version 0.7).

## Change Log

| Version | Date       | Change                                                                                                                                                                                                   |
| ------- | ---------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0.1     | 2026-12-05 | Initial target architecture: hexagonal, by component, API-first backend                                                                                                                                  |
| 0.2     | 2026-12-07 | Naming: ports end in `Port`, adapters in `Adapter`                                                                                                                                                       |
| 0.3     | 2026-12-07 | Golem alignment: Chat API follows Golem's contract over WebSocket (ADR-013); Knowledge designed to become a Golem service (ADR-014); Identity extractable (ADR-015)                                      |
| 0.4     | 2026-12-12 | Migration step 0.6: the Model Gateway has its own ChatMessage in `model_gateway/domain/`; ADR-007 updated; layer map shows each context's domain                                                         |
| 0.5     | 2027-01-01 | Migration step 1: ADR-009 implemented (one database, tables per context, migrations at start); ADR-011 source ID in each chunk; ADR-012 statuses in use, stale runs; dependency rule 8; Source an entity |
| 0.6     | 2027-01-01 | Layer map: the web client starts in `clients/web/`, then moves to its own repository                                                                                                                     |
| 0.7     | 2027-01-01 | ADR-009: the migrations run with foreign keys off on SQLite                                                                                                                                              |
| 0.8     | 2027-01-01 | ADR-006 implemented: `ChatModelFactoryPort`, models described in `config.yaml` and chosen by each session; layer map updated                                                                             |
| 0.9     | 2027-01-02 | ADR-006: the chat models are created with all the decoding parameters of a session, not only the temperature                                                                                             |
| 1.0     | 2027-01-02 | Layer map, rule 5: `LangChainChatModelFactoryAdapter` creates the chat model adapters (ADR-006)                                                                                                          |
