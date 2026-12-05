# Domain Design — Chatterpy

_Last updated: 2026-12-05_

## Overview

Chatterpy lets one person hold several separate conversations (sessions) with a large language model, and ground the
answers of each session on its own documents. Its core operations are answering a question within a session, managing
the sessions of a workspace, and adding documents (PDF files, Wikipedia pages) to a session's knowledge space.

This design describes the domain as it is implemented in Chatterpy 0.2.0. It is derived from the code and from the
[requirements](../requirements/README.md); where the code and the model differ, the text says so.

## Domain Model

```mermaid
classDiagram
    direction LR

    namespace WorkspaceAggregate {
        class Workspace {
            <<Aggregate root>>
            currentSessionId : SessionId
            createSession() Session
            switchSession(id)
            deleteSession(id)
            listSessions()
        }
        class Session {
            <<Entity>>
            id : SessionId
            name : SessionName
            knowledgeSpaceId : KnowledgeSpaceId
            nameFromFirstMessage(text)
        }
        class Conversation {
            <<Entity>>
            history : Message list
            add(message)
            clear()
            messagesForModel() Message list
        }
        class Message {
            <<Value object>>
            role : Question / Answer / Context / Summary
            content : text
        }
        class SessionName {
            <<Value object>>
            text : max 40 characters
        }
    }

    namespace KnowledgeSpaceAggregate {
        class KnowledgeSpace {
            <<Aggregate root>>
            id : KnowledgeSpaceId
            name : text
            collectionName : text
            embeddingModel : text
            createdAt : timestamp
            store(chunks)
            retrieve(question, k) RetrievedContext
        }
        class Chunk {
            <<Value object>>
            text : text
        }
    }

    class Instructions {
        <<Value object>>
        text : system message
    }
    class MemoryPolicy {
        <<Value object>>
        kind : buffer / window / summary
        windowSize : exchanges
    }
    class Source {
        <<Value object>>
        PDF file or folder
        Wikipedia page URL
    }
    class RetrievedContext {
        <<Value object>>
        chunks : Chunk list
    }

    Workspace "1" *-- "1..*" Session : contains
    Session "1" *-- "1" Conversation : has
    Session *-- SessionName
    Conversation "1" *-- "0..*" Message : history
    Conversation --> Instructions : starts with
    Conversation --> MemoryPolicy : trimmed by
    Session ..> KnowledgeSpace : by ID, same value as SessionId
    KnowledgeSpace "1" *-- "0..*" Chunk : stores
    Source ..> Chunk : ingested as
    KnowledgeSpace ..> RetrievedContext : returns
```

Solid diamonds are containment inside an aggregate. Dotted arrows cross an aggregate boundary or show what a value
object is turned into. The two aggregates refer to each other only by ID.

## Contents

| Document                                      | What it contains                                                    |
| --------------------------------------------- | ------------------------------------------------------------------- |
| [Ubiquitous language](ubiquitous-language.md) | The glossary: one term per concept, synonyms and homonyms to avoid  |
| [Entities and value objects](entities.md)     | Each concept, its attributes, lifecycle and where it is in the code |
| [Aggregates](aggregates.md)                   | The two aggregates and the invariants they enforce                  |
| [Domain events](events.md)                    | What happens in the domain, and the answer flow as a sequence       |
| [Bounded contexts](bounded-contexts.md)       | The three contexts and the context map                              |

## Summary

| Item             | Count |
| ---------------- | ----- |
| Bounded contexts | 3     |
| Aggregates       | 2     |
| Entities         | 4     |
| Value objects    | 10    |
| Domain services  | 6     |
| Domain events    | 12    |

## Design Decisions

1. **The Workspace is an aggregate root.** The rules "there is always at least one session" and "exactly one session is
   current" span all sessions, so the object that holds all sessions must enforce them. In the code this is
   `SessionManager`; the domain calls it Workspace. A workspace lives as long as the CLI process or the browser tab.
2. **KnowledgeSpace is a separate aggregate.** It has a different lifecycle (its chunks stay on disk after the process
   ends) and DataWaeve changes it without loading any session. Session refers to it by ID only.
3. **The knowledge space ID equals the session ID.** This lets any process, DataWaeve included, find a session's
   knowledge space from the session ID alone, with no shared state. It is a deliberate shared kernel between the
   Conversation and Knowledge contexts.
4. **Conversation is an entity inside Session.** It has no identity of its own and is never addressed outside its
   session, but its history changes over time.
5. **Messages are value objects, and the code uses LangChain's message types directly.** The Conversation context
   conforms to LangChain's message model instead of defining its own.
6. **Retrieved context is stored in the history as a message.** This is today's behaviour, and the cause of
   [known limitation 1](../requirements/README.md#known-limitations). The model shows it as a `Context` message.
7. **Domain events are implicit.** The code has no event mechanism; each event below corresponds to a state change
   and, today, only to a log line.
8. **Access to models is a generic context behind an anti-corruption layer.** Provider differences (parameter names,
   authentication, URLs) are translated in the Model Gateway, so the other contexts are provider-independent.
9. **Configuration is a global shared kernel.** All contexts read the same settings object, loaded once at start.

## Open Questions

- When users arrive (roadmap step 4), does the Workspace become owned by a user, or does Session become the aggregate
  root with the workspace rules moved to a service?
- Should retrieved context become a value object attached to the answer, instead of a message in the history?
- Should a KnowledgeSpace record which sources it contains, so it can list them and skip duplicates?
- Should deleting a session also delete its knowledge space (a reaction to `SessionDeleted`)?
- Should the session ID and the knowledge space ID be decoupled, so a knowledge space could be shared between
  sessions?

## Change Log

| Version | Date       | Change                                            |
| ------- | ---------- | ------------------------------------------------- |
| 0.1     | 2026-12-05 | Initial design, derived from Chatterpy 0.2.0 code |
