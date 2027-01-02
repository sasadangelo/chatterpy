# Bounded Contexts — Chatterpy

_Part of the [Chatterpy domain design](README.md)._

## Conversation (core)

- **Responsibility:** holds each user's sessions and turns each question into an answer, with the right history.
- **Owns:** the Session aggregate (Session, Conversation, Message); SessionSettings; DecodingParameters; MemoryPolicy; the
  Answering and Summarising services.
- **Code:** `conversation/` (0.2.0: `chatbot/`, `memory/`).

## Knowledge (supporting)

- **Responsibility:** keeps each session's documents and finds the parts relevant to a question.
- **Owns:** the KnowledgeSpace aggregate and its Sources; RetrievalSettings; the
  Ingestion and Retrieval services.
- **Code:** `knowledge/` (0.2.0: `rag/`, `datasources/`, `datawaeve/`, `databases/`).

## Model Gateway (generic)

- **Responsibility:** gives the other contexts one way to use chat and embedding models, whatever the provider.
- **Owns:** ModelSettings; ChatMessage, the language of its chat model port; the Chat model and Embedding model
  services; the translation of settings and messages into each provider's terms. No aggregate: it keeps no state.
- **Code:** `model_gateway/` (0.2.0: `protocols/`, `embeddings/`).

## Identity (generic)

- **Responsibility:** knows who the users are and authenticates them, so the other contexts can check ownership.
- **Owns:** the User aggregate; the registration and authentication services.
- **Code:** none yet; `identity/` arrives with roadmap step 4.

The interfaces (the API, and in 0.2.0 the CLI `chatterpy_app.py`, the GUI `chatterpy_gui.py` and `gui/`, DataWaeve
`datawaeve_app.py`) are not contexts: they are entry points that call the contexts' application services. `core/`
(configuration and logging) is shared by all of them.

## Context Map

```mermaid
graph LR
    subgraph Chatterpy
        CONV["Conversation<br/>(core)"]
        KNOW["Knowledge<br/>(supporting)"]
        GATE["Model Gateway<br/>(generic)"]
        IDEN["Identity<br/>(generic)"]
    end

    subgraph External
        OLL[Ollama]
        OAI[OpenAI-compatible server]
        WX[IBM WatsonX]
        QD[("Qdrant (local)")]
        WIKI[Wikipedia]
    end

    CONV -->|"Customer/Supplier: retrieve, ingest"| KNOW
    CONV -.-|"Shared Kernel: session ID = knowledge space ID"| KNOW
    CONV -->|"Customer/Supplier: stream, invoke"| GATE
    KNOW -->|"Customer/Supplier: embeddings"| GATE
    CONV -->|"Customer/Supplier: owner"| IDEN
    KNOW -->|"Customer/Supplier: owner"| IDEN
    GATE -->|ACL| OLL
    GATE -->|ACL| OAI
    GATE -->|ACL| WX
    KNOW -->|Conformist| QD
    KNOW -->|ACL| WIKI
```

### Relationships

| From          | Pattern               | To                      | Notes                                                                                                                                                                                                                                                                   |
| ------------- | --------------------- | ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Conversation  | Customer/Supplier     | Knowledge               | Conversation asks for retrieval from a session's knowledge space, and asks for its deletion when the session is deleted.                                                                                                                                                |
| Conversation  | Shared Kernel         | Knowledge               | Both use the same ID for a session and its knowledge space, so either side can find the other with no shared state.                                                                                                                                                     |
| Conversation  | Customer/Supplier     | Model Gateway           | Asks for the chat model each session has chosen, by provider, name and decoding parameters; streams answers and, with the summary policy, requests summaries; translates its `Message` to `ChatMessage`.                                                                |
| Knowledge     | Customer/Supplier     | Model Gateway           | Embeds chunks and questions. Today only Ollama provides embeddings.                                                                                                                                                                                                     |
| Conversation  | Customer/Supplier     | Identity                | Sessions record their owner's ID; the API passes the authenticated user to every operation.                                                                                                                                                                             |
| Knowledge     | Customer/Supplier     | Identity                | Knowledge spaces record their owner's ID, the same as their session's.                                                                                                                                                                                                  |
| Model Gateway | Anti-Corruption Layer | Ollama, OpenAI, WatsonX | Converts its `ChatMessage` to and from LangChain's types, and translates parameter names (e.g. max tokens → `num_predict` for Ollama, repeat penalty → `frequency_penalty` for OpenAI), leaves out those a provider does not have, and translates URLs and credentials. |
| Knowledge     | Conformist            | Qdrant                  | Uses Qdrant's collections and LangChain's Qdrant store as they are; a knowledge space is one collection.                                                                                                                                                                |
| Knowledge     | Anti-Corruption Layer | Wikipedia               | A Wikipedia Source turns a page URL into plain text, picking the language edition from the URL.                                                                                                                                                                         |
| All contexts  | Shared Kernel         | Configuration (`core/`) | The settings model, read at start from `config.yaml` and `.env` by the composition root, which passes each context what it needs.                                                                                                                                       |
