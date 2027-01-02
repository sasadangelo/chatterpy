# Domain Design — Chatterpy

_Last updated: 2027-01-02_

## Overview

Chatterpy lets its users hold several separate conversations (sessions) with a large language model, and ground the
answers of each session on its own documents. Its core operations are answering a question within a session, managing
a user's sessions, and adding documents (PDF files, Wikipedia pages) to a session's knowledge space.

This design describes the domain model of the [target architecture](../architecture/README.md): a stateless backend
serving many users through an API. It was first derived from the Chatterpy 0.2.0 code and the
[requirements](../requirements/README.md); the points where today's code still differs are listed in
[Differences from Chatterpy 0.2.0](#differences-from-chatterpy-020).

## Domain Model

```mermaid
classDiagram
    direction LR

    namespace ConversationContext {
        class Session {
            <<Aggregate root>>
            id : UUID
            ownerId : UUID
            name : text, max 40 characters
            knowledgeSpaceId : UUID
            createdAt : timestamp
            nameFromFirstMessage(text)
            rename(name)
            chooseModel(provider, model, parameters)
            changeParameter(name, value)
            changeSystemMessage(text)
            useDocuments(enabled)
        }
        class SessionSettings {
            <<Value object>>
            provider, model : text
            systemMessage : text
            ragEnabled : yes / no
        }
        class DecodingParameters {
            <<Value object>>
            temperature, topP, repeatPenalty : number, optional
            maxTokens, topK, contextSize : integer, optional
        }
        class Conversation {
            <<Entity>>
            history : Message list
            add(message)
            clear()
        }
        class Message {
            <<Value object>>
            role : user / assistant / context / summary
            content : text
            metadata : map
            createdAt : timestamp
        }
        class MemoryPolicy {
            <<Value object>>
            kind : buffer / window / summary
            windowSize : exchanges
            select(history) to summarise, to keep
        }
    }

    namespace KnowledgeContext {
        class KnowledgeSpace {
            <<Aggregate root>>
            id : UUID
            ownerId : UUID
            name : text
            collectionName : text
            embeddingModel : text
            vectorSize : integer
            distanceFunction : text
            createdAt : timestamp
            ingest(source)
            retrieve(question, k) chunk list
        }
        class Source {
            <<Entity>>
            id : UUID
            kind : PDF / Wikipedia page
            name : text
            location : path or URL
            contentHash : text
            status : pending / ready / failed
            chunkCount : integer
        }
        class RetrievalSettings {
            <<Value object>>
            topKChunks, minRelevanceScore
            chunkSize, chunkOverlap
            embeddingModel, vectorSize, distance
        }
        class ScoredChunk {
            <<Value object>>
            text, score
        }
    }

    namespace ModelGatewayContext {
        class ModelSettings {
            <<Value object>>
            provider, apiUrl, modelName
            parameters
        }
        class ChatMessage {
            <<Value object>>
            role : system / user / assistant
            content : text
        }
    }

    namespace IdentityContext {
        class User {
            <<Aggregate root>>
            id : UUID
            username : text
            email : text
            passwordHash : text
            createdAt : timestamp
        }
    }

    User ..> Session : owns, by ownerId
    User ..> KnowledgeSpace : owns, by ownerId
    Session "1" *-- "1" Conversation : has
    Session --> SessionSettings : answers with
    SessionSettings --> DecodingParameters : generates with
    SessionSettings ..> ModelSettings : chooses, by provider and model name
    Conversation "1" *-- "0..*" Message : history
    Conversation --> MemoryPolicy : trimmed by
    Session ..> KnowledgeSpace : by ID, same value as Session id
    KnowledgeSpace "1" *-- "0..*" Source : contains
    KnowledgeSpace --> RetrievalSettings : split, embedded and searched with
    KnowledgeSpace ..> ScoredChunk : found by a search
    Message ..> ChatMessage : translated into, for a prompt
```

Each namespace is a bounded context, with the same name as its package in `src/chatterpy/` (`conversation`,
`knowledge`, `model_gateway`, and `identity` from roadmap step 4). Solid diamonds are containment inside an aggregate.
Dotted arrows cross an aggregate or context boundary, or show what a value object is turned into. The three aggregates
refer to each other only by ID.

The Model Gateway has no aggregate: it keeps no state of its own, and its value objects say how to call a model
(ModelSettings) and what a prompt is made of (ChatMessage). Conversation translates its Messages into ChatMessages
when it builds a prompt, so the Model Gateway never depends on Conversation.

Chunks, the session name, the system message and the IDs are plain attributes (text, UUID), not value objects: see
design decision 12.

There is no "current session" in the model: which session a person is looking at is state of the client (web
frontend, CLI), and every request names its session explicitly
([ADR-004](../architecture/decisions.md#adr-004--the-backend-is-stateless-the-current-session-belongs-to-the-client)).

## Contents

| Document                                      | What it contains                                                    |
| --------------------------------------------- | ------------------------------------------------------------------- |
| [Ubiquitous language](ubiquitous-language.md) | The glossary: one term per concept, synonyms and homonyms to avoid  |
| [Entities and value objects](entities.md)     | Each concept, its attributes, lifecycle and where it is in the code |
| [Aggregates](aggregates.md)                   | The three aggregates and the invariants they enforce                |
| [Domain events](events.md)                    | What happens in the domain, and the answer flow as a sequence       |
| [Bounded contexts](bounded-contexts.md)       | The four contexts and the context map                               |

## Summary

| Item             | Count |
| ---------------- | ----- |
| Bounded contexts | 4     |
| Aggregates       | 3     |
| Entities         | 5     |
| Value objects    | 9     |
| Domain services  | 6     |
| Domain events    | 15    |

## Design Decisions

1. **Session is an aggregate root, owned by a User.** Each session is loaded, changed and saved on its own, by its
   owner. The rules that spanned all sessions in 0.2.0 ("at least one session", "exactly one is current") describe
   what a person sees, so they move to the clients: a client creates a session when the list is empty and remembers
   which one is selected. Replaces the Workspace aggregate of version 0.1 of this design.
2. **KnowledgeSpace is a separate aggregate.** It has a different lifecycle (its chunks stay on disk after the process
   ends) and DataWaeve changes it without loading any session. Session refers to it by ID only.
3. **The knowledge space ID equals the session ID.** This lets any process, DataWaeve included, find a session's
   knowledge space from the session ID alone, with no shared state. It is a deliberate shared kernel between the
   Conversation and Knowledge contexts.
4. **Conversation is an entity inside Session.** It has no identity of its own and is never addressed outside its
   session, but its history changes over time.
5. **Message is a domain value object of its own.** It has a role (user, assistant, context, summary), content,
   metadata and a creation time, so it can be persisted and tested without any framework. Conversation translates it
   into the Model Gateway's ChatMessage (context and summary become system messages), and the Model Gateway's
   adapters convert ChatMessage to and from LangChain's types
   ([ADR-007](../architecture/decisions.md#adr-007--the-domain-has-its-own-message-type-langchain-stays-in-adapters)).
6. **Retrieved context is not stored in the history.** It is passed to the model as a `context` message for the
   current question only. This removes [known limitation 1](../requirements/README.md#known-limitations).
7. **Domain events are implicit.** The code has no event mechanism; each event below corresponds to a state change
   and, today, only to a log line.
8. **Access to models is a generic context behind an anti-corruption layer.** Provider differences (parameter names,
   authentication, URLs) are translated in the Model Gateway, so the other contexts are provider-independent.
9. **Configuration is read by the composition root only.** Contexts receive the settings they need instead of reading
   a global object ([ADR-005](../architecture/decisions.md#adr-005--one-composition-root-no-global-configuration-in-the-contexts)).
10. **Identity is a fourth bounded context.** It owns the User aggregate. Sessions and knowledge spaces record their
    owner's ID, and every operation on them checks it
    ([ADR-010](../architecture/decisions.md#adr-010--identity-is-a-fourth-bounded-context-ownership-is-checked-in-application-services)).
11. **Deleting a session deletes its knowledge space.** The knowledge space reacts to `SessionDeleted`, which removes
    the orphaned collections of 0.2.0 ([known limitation 4](../requirements/README.md#known-limitations)).
12. **A value object only when it groups values or has variants.** Message, SessionSettings, DecodingParameters, MemoryPolicy,
    Embedding, ScoredChunk, RetrievalSettings, ModelSettings and ChatMessage hold several values that only make sense together, so they are
    value objects. A single value with a rule is a plain attribute, and the rule lives in the method of the root that sets it: the session name is
    text, shortened by `Session.nameFromFirstMessage`; the IDs are UUIDs; a chunk is text, and only a search
    result pairs it with a score (ScoredChunk); the system message is text.
    Replaces the SessionName, Instructions, Chunk, RetrievedContext and ID value objects of version 0.2.
13. **Every concept belongs to one bounded context, and so to one package.** The domain objects of each context are
    in its `domain/` package and are used by the other contexts only through its ports: the Model Gateway's
    ChatMessage is in `model_gateway/domain/`, published by `ChatModelPort`. Summarising is a Conversation service,
    because it decides what a history keeps; the Model Gateway only writes the text.
14. **Source is an entity inside the KnowledgeSpace aggregate.** Each ingested document is recorded with its ID,
    status (pending, ready, failed), number of chunks and a hash of its content, so a session's documents can be
    listed and deleted one by one, and the same document is not ingested twice into a knowledge space
    ([known limitations 5 and 6](../requirements/README.md#known-limitations)). Its chunks stay in the vector store.
    Settled with the [database design](../db-design.md).
15. **The settings of a session are a value object of the Session.** SessionSettings (provider, model, decoding parameters,
    system message, RAG on or off) belongs to one session, has no identity, and is replaced as a whole by the methods of the
    root, which hold its rules. It is stored with the session. A new session copies the application's defaults, so a
    later change of the defaults does not alter a conversation already started. The system message moves there from
    Conversation, which is only the history.
16. **A session names its model; the Model Gateway knows how to reach it.** SessionSettings has the provider and the name
    of a model, and how it must generate text (DecodingParameters); its URL, its credentials and any other parameter are
    ModelSettings, which Conversation does not store. The two meet in `ChatModelFactoryPort`, which gives the chat model
    for a name and some parameters, or says that it is not available
    ([ADR-006](../architecture/decisions.md#adr-006--chat-models-are-created-per-session-settings)).
17. **RAG has two switches, and both must be on.** The one of the configuration is for every session, and also stops
    documents from being added. The one of a session only keeps its documents out of its answers. The first is not
    copied into the second, so turning it on again gives every session its documents back.

18. **The decoding parameters are the same six for every provider, each with one range.** DecodingParameters cannot hold a
    value out of range, wherever it comes from: `config.yaml` or a person. When a provider has no equivalent for one of
    them, the Model Gateway does not send it, and the interfaces say that it has no effect.

## Differences from Chatterpy 0.2.0

Where Chatterpy 0.2.0 differed from this model, and the [migration step](../architecture-migration.md) that aligns it.

| Model                                          | Chatterpy 0.2.0                                                    | Migration step | Status |
| ---------------------------------------------- | ------------------------------------------------------------------ | -------------- | ------ |
| Configuration passed by the composition root   | Global `chatterpy_config` read by 18 modules                       | 0.2            | Done   |
| Each context in its own package, with ports    | `chatbot/`, `rag/`, `protocols/`, `memory/`, ...                   | 0.3–0.6        | Done   |
| Message is a domain type                       | LangChain `HumanMessage`, `AIMessage`, `SystemMessage`             | 0.6            | Done   |
| Retrieved context is not stored                | Stored in the history as a `SystemMessage` on every question       | 0.6            | Done   |
| Session is the aggregate root                  | `SessionManager` holds all sessions and the current one, in memory | 0.3, 0.7       | Done   |
| Deleting a session deletes its knowledge space | The collection stays on disk                                       | 0.7            | Done   |
| Sessions and knowledge spaces are persisted    | Kept in memory; lost at every restart                              | 1              | Done   |
| Source is an entity, recorded with its status  | Not recorded: documents cannot be listed, duplicates are ingested  | 1              | Done   |
| Each session has its own settings              | One model and one system message for every session                 | 2              | Done   |
| Sessions and knowledge spaces have an owner    | No users                                                           | 4              | To do  |

## Open Questions

- Should the session ID and the knowledge space ID be decoupled, so a knowledge space could be shared between sessions
  or users (roadmap: shared spaces)?
- Should the backend guarantee that a new user starts with one session, or leave it to the clients?

## Change Log

| Version | Date       | Change                                                                                                                                                                                                                                                                           |
| ------- | ---------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0.1     | 2026-12-05 | Initial design, derived from Chatterpy 0.2.0 code                                                                                                                                                                                                                                |
| 0.2     | 2026-12-05 | Aligned with the target architecture: Workspace aggregate removed, Session becomes the root and is owned by a User; Identity context and User aggregate added; Message becomes a domain type; retrieved context no longer stored; deleting a session deletes its knowledge space |
| 0.3     | 2026-12-07 | Value objects kept only where they group values or have variants (5 instead of 11); session name, IDs, chunks, system message become plain attributes                                                                                                                            |
| 0.4     | 2026-12-12 | MemoryPolicy chooses the messages to keep and to summarise (`select`); the Summarising service writes the summary; Conversation no longer builds the prompt                                                                                                                      |
| 0.5     | 2026-12-12 | Domain model drawn by bounded context; RetrievalSettings, ModelSettings and the Model Gateway's ChatMessage in the diagram (6 value objects); design decision 13; status of each difference from 0.2.0                                                                           |
| 0.6     | 2026-12-12 | Migration step 0.7: Session is the aggregate root in the code, kept by a SessionRepositoryPort; deleting a session deletes its knowledge space                                                                                                                                   |
| 0.7     | 2026-12-12 | Database design for step 1: Source becomes an entity of the KnowledgeSpace aggregate (decision 14); KnowledgeSpace records vector size and distance function; open question on sources settled; differences table repaired                                                       |
| 0.8     | 2026-12-12 | Migration step 1: sessions, knowledge spaces and sources persisted; Source is an entity in the code; Embedding value object                                                                                                                                                      |
| 0.9     | 2027-01-01 | Aligned with requirements 0.9: source status, duplicate and embedding settings in the glossary; a source's ingestion ends once; SourceAdded, SourceIngestionFailed, KnowledgeSpaceDeleted events; clients select the most recent session and share the sessions; 5 entities      |
| 1.0     | 2027-01-01 | Migration step 2: minimum relevance score in RetrievalSettings; ScoredChunk value object, a chunk found by a search with its score (7 value objects)                                                                                                                             |
| 1.1     | 2027-01-01 | The default session name is "New chat", in the language of the interface                                                                                                                                                                                                         |
| 1.2     | 2027-01-01 | Migration step 2: SessionSettings value object, owned by Session (decisions 15 to 17; open question settled); the system message leaves Conversation; SessionSettingsChanged event; 8 value objects, 15 events                                                                   |
| 1.3     | 2027-01-02 | DecodingParameters value object: a session has all the decoding parameters, not only the temperature (decisions 12, 15, 16 and 18); 9 value objects                                                                                                                              |
| 1.4     | 2027-01-02 | SessionSettings: a session created before them keeps its settings also when one is set to its default                                                                                                                                                                            |
