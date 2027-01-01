# Chatbot Evolution Roadmap

This document describes a gradual evolution path for Chatterpy, starting from the chatbot built in the [LangChain tutorials](https://github.com/sasadangelo/langchain-tutorials) (Chatterpy 0.1.0), moving from a local experimental project to a more serious and extensible conversational platform.

## Chatterpy and Golem

Chatterpy is where a chatbot and its RAG are built from scratch and understood. The system that remains at the end is
[Golem](https://github.com/sasadangelo/golem-control-plane), an agentic platform: a Golem agent without skills is a chatbot, so Golem does everything Chatterpy
does, and more. Two choices follow:

- Chatterpy's Chat API follows Golem's conversation contract, so the `golem` CLI and one web client work with both
  systems ([ADR-013](architecture/decisions.md#adr-013--the-chat-api-follows-golems-conversation-contract)).
- Chatterpy's Knowledge context is designed to become Golem's RAG service, which Golem does not have yet
  ([ADR-014](architecture/decisions.md#adr-014--knowledge-is-designed-to-become-a-golem-platform-service)).
- Chatterpy's Identity context (users, login, ownership) is self-contained, so that it can be extracted as a package
  and reused by Golem and by other projects
  ([ADR-015](architecture/decisions.md#adr-015--identity-is-self-contained-ready-to-be-extracted-and-reused)).

## Current State

The project already supports important concepts:

- chat conversation management
- session introduction
- multiple sessions, with automatic session names; deleting a session deletes its documents
- one knowledge space (Qdrant collection) per session, with document upload from the chat
- Streamlit UI
- RAG integration
- document ingestion through CLI tools
- since 0.4.0, code organised by bounded context (conversation, knowledge, model gateway) with ports and adapters, a
  composition root, and architecture rules checked by import-linter

However, there are still some structural gaps before considering the chatbot a more complete application:

- sessions are not persisted, so conversations are lost when the application stops
- frontend and backend are still tightly coupled
- user management does not exist yet
- authorization and tenancy are not present
- the current UI is still a tutorial UI, not a production-style chat interface

## Guiding Principles

The roadmap should follow a gradual and coherent architecture-first approach:

1. fix the current RAG/session boundary (done: one knowledge space per session)
2. introduce persistence
3. refine the domain model where needed
4. expose stable APIs
5. add user management
6. enforce authorization
7. improve the UX on top of stable foundations

The goal is to avoid building advanced UI or authentication features on top of an unstable in-memory architecture.

## Recommended Evolution Order

### 1. Introduce persistence immediately

Persistence should be the next major step.

Today, if the chatbot is stopped, all sessions and messages are lost. This is the biggest limitation of the current architecture.

A good first choice is **SQLite**, because it is:

- simple to introduce
- easy to explain in a tutorial
- sufficient for local development
- easy to migrate later to PostgreSQL

The first persisted entities should be:

- sessions
- messages
- RAG spaces / collections
- source metadata
- session settings

Suggested initial schema:

#### `users`

- `id`
- `username`
- `email` nullable at first
- `password_hash` nullable at first
- `created_at`

#### `sessions`

- `id`
- `user_id` nullable at first
- `title`
- `knowledge_space_id`
- `model_provider`
- `model_name`
- `temperature`
- `system_prompt`
- `rag_enabled`
- `created_at`
- `updated_at`

#### `messages`

- `id`
- `session_id`
- `role`
- `content`
- `metadata_json`
- `created_at`

#### `knowledge_spaces`

- `id`
- `name`
- `vector_collection_name`
- `embedding_provider`
- `embedding_model`
- `created_at`

#### `sources`

- `id`
- `knowledge_space_id`
- `type`
- `original_name`
- `uri`
- `status`
- `created_at`

### 2. Move configuration from global-only to layered configuration

Today most configuration is in `config.yaml`. That is still useful, but no longer enough.

The recommended direction is to introduce three levels of configuration:

#### Application defaults

Stored in `config.yaml`:

- default LLM provider
- default model
- default embedding provider/model
- database path
- vector database settings
- minimum relevance score of a retrieved chunk
- context size of each model, for the prompt's token budget

#### Session settings

Stored in the database for each session:

- provider
- model
- temperature
- system prompt
- RAG enabled/disabled
- associated knowledge space

#### Runtime request options

Optional future overrides for single requests.

This keeps `config.yaml` as the source of technical defaults, while allowing each session to have its own behavior.

This also works well for both UI and text mode:

- the UI can edit these settings visually
- the CLI can expose commands to change them

### 3. Introduce backend APIs for chat and RAG

Once persistence and the domain model are stable, it makes sense to separate frontend and backend.

Recommended backend capabilities:

#### Chat API

The same contract as Golem's conversations, with Chatterpy as the agent `chatterpy`:

- agent status
- create, list and delete conversations (a conversation is a session)
- chat over a WebSocket, with the answer streamed fragment by fragment
- rename a conversation and list its messages, proposed to Golem as extensions of the contract

#### RAG API

- create knowledge space
- list knowledge spaces
- upload documents
- ingest URLs
- list sources
- delete sources

Suggested technology:

- **FastAPI** for the backend

At that point:

- the `golem` CLI replaces Chatterpy's chat CLI
- DataWaeve becomes a client of the RAG API
- chat logic and ingestion logic become reusable across interfaces

### 4. Add local registered users

After persistence and APIs, introduce user registration and login.

This is the right moment because:

- ownership can already be represented in the database
- sessions and knowledge spaces can be tied to a user
- the architecture is ready for protected APIs

Initial features:

- user registration
- login
- password hashing
- session cookie or token-based authentication

Authentication is needed by every project, Golem included, so it is built as a self-contained package: no other part
of Chatterpy is imported by it, the others know a user only by an ID, and it brings its own FastAPI router.

### 5. Add authorization and tenancy

After user registration, enforce ownership rules.

Minimum rules:

- a user can only see their own sessions
- a user can only see their own knowledge spaces
- a user can only upload sources into their own spaces

Possible future evolution:

- shared spaces
- organizations or teams
- admin role

This is the real transition from a personal app to a multi-user system.

### 6. Redesign the user experience

The new UX should come after persistence, APIs, and auth are already in place.

Target direction:

- layout similar to ChatGPT or OpenWebUI
- left sidebar with sessions/conversations
- main chat area
- bottom composer
- settings panel
- knowledge management page for uploads and indexing

The web client lives in its own repository and is shared with Golem: it speaks the same contract to both systems.

This avoids rebuilding the UI multiple times while the backend is still changing.

### 7. Move Knowledge and Identity to Golem

Golem needs a RAG and users, and Chatterpy's Knowledge and Identity contexts provide them:

- extract the Knowledge context into a service next to the Golem Control Plane, with Qdrant in server mode
- add an MCP server so that Golem agents can search knowledge spaces as a tool (agentic RAG)
- keep the REST RAG API for the web client and DataWaeve
- connect Chatterpy to the same service
- move Identity to its own repository as a package used by Chatterpy, the knowledge service and Golem

## Proposed Lesson Sequence

Released lessons: 1–10 in Chatterpy 0.1.0; lesson 11 (sessions, multiple sessions, a knowledge space per session) in
0.2.0.

### Lesson 12 — From tutorial code to a designed platform (Chatterpy 0.4.0)

Applies the methods of the Python articles on requirements, domain design and architecture to Chatterpy, and links
to them instead of explaining them again:

- requirements reverse-engineered from the existing code
- the domain model: why the Workspace aggregate disappears and Session becomes an aggregate root
- the target architecture: hexagonal modular monolith by bounded context, stateless and API-first backend
- the refactoring that brings the code there without changing its features (migration step 0): one package,
  characterisation tests, a composition root, application services, ports and adapters, a domain message type

Chatterpy 0.3.0 is an intermediate release with the documents and the first half of the refactoring; 0.4.0
completes it (migration steps 0.4 to 0.7).

### Lesson 13 — Persistence with SQLite

- introduce repositories
- persist sessions and messages
- persist knowledge spaces and sources
- restore data on startup
- SQLite adapters for the repository ports introduced in lesson 12
- associate each session with a RAG space

### Lesson 14 — Per-session settings

- move model/provider/temperature/system prompt into session settings
- keep `config.yaml` as defaults
- allow current CLI and UI to read and modify those settings
- retrieve only relevant chunks: a minimum similarity score, so a greeting gets no context
- keep the prompt within the session model's context: a token budget, whatever the memory policy

### Lesson 15 — Backend APIs

- introduce FastAPI
- chat endpoints that follow Golem's conversation contract, with WebSocket streaming
- RAG ingestion endpoints, with background ingestion jobs
- chat from the `golem` CLI; DataWaeve as an API client

### Lesson 16 — Registered users

- user registration
- login
- data ownership
- protected APIs

### Lesson 17 — Authorization and tenancy

- enforce per-user isolation
- prepare for roles and sharing models

### Lesson 18 — New UX

- ChatGPT/OpenWebUI-style interface, shared with Golem
- sessions/conversations sidebar
- knowledge management view
- settings editor
- upload from browser

### After the tutorial — Knowledge and Identity move to Golem: from a RAG pipeline to an agentic RAG

Not a lesson of this tutorial: this work happens in the [Golem](https://github.com/sasadangelo/golem-control-plane)
project. The tutorial ends with lesson 18; Chatterpy then uses the Golem knowledge service through an HTTP adapter.

- the Knowledge context becomes a Golem service
- an MCP interface for agents next to the REST API
- a Golem agent decides when to search, and with which query
- Chatterpy and Golem share the same knowledge spaces
- Identity becomes a package shared by Chatterpy and Golem

## Notes on Naming

_Superseded by the [domain design](domain-design/README.md): `SessionManager` is replaced by a session
repository and the application services in lesson 12. The notes below are kept for the record._

At this stage, it is not necessary to remove `Session` or `SessionManager`.

In the current codebase:

- `Session` already represents a chat instance with its own history
- `SessionManager` already manages multiple chat instances
- `Conversation` appears to be the object that stores the sequence of exchanged messages inside a session

So, in practice, `Conversation` is not a replacement for `Session`; it is part of a `Session`.

A clearer interpretation is:

- `Session` = the top-level chat container selected by the user
- `Conversation` = the message history inside that session
- `SessionManager` = the component that creates, selects, lists, and deletes sessions

This means there is no need to rename everything immediately.

A reasonable evolution is:

- keep `Session` and `SessionManager`
- persist them
- associate each `Session` with a RAG space
- only reconsider naming later if the domain model truly requires it

This avoids introducing conceptual churn without functional value.

## Summary

Recommended priority:

1. fix session/RAG collection isolation
2. persistent sessions and RAG spaces
3. per-session settings
4. backend APIs
5. registered users
6. authorization and tenancy
7. modern UX, shared with Golem
8. Knowledge and Identity moved to Golem

This order gives the project a clean path from tutorial code to a more serious chatbot platform, and hands its RAG
to Golem at the end.
