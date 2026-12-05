# Bounded Contexts — Chatterpy

_Part of the [Chatterpy domain design](README.md)._

## Conversation (core)

- **Responsibility:** holds the person's sessions and turns each question into an answer, with the right history.
- **Owns:** the Workspace aggregate (Workspace, Session, Conversation, Message, SessionName); Instructions;
  MemoryPolicy; the Answering and Summarising services.
- **Code:** `chatbot/`, `memory/`.

## Knowledge (supporting)

- **Responsibility:** keeps each session's documents and finds the parts relevant to a question.
- **Owns:** the KnowledgeSpace aggregate (KnowledgeSpace, Chunk); Source; RetrievedContext; RetrievalSettings; the
  Ingestion and Retrieval services.
- **Code:** `rag/`, `datasources/`, `datawaeve/`, `databases/`.

## Model Gateway (generic)

- **Responsibility:** gives the other contexts one way to use chat and embedding models, whatever the provider.
- **Owns:** ModelSettings; the Chat model and Embedding model services; the translation of settings into each
  provider's terms.
- **Code:** `protocols/`, `embeddings/`.

The interfaces (CLI `chatterpy_app.py`, GUI `chatterpy_gui.py` and `gui/`, DataWaeve `datawaeve_app.py`) are not
contexts: they are entry points that call the Conversation and Knowledge contexts. `core/` (configuration and logging)
is shared by all of them.

## Context Map

```mermaid
graph LR
    subgraph Chatterpy
        CONV["Conversation<br/>(core)"]
        KNOW["Knowledge<br/>(supporting)"]
        GATE["Model Gateway<br/>(generic)"]
    end

    subgraph External
        OLL[Ollama]
        OAI[OpenAI-compatible server]
        WX[IBM WatsonX]
        QD[("Qdrant (local)")]
        WIKI[Wikipedia]
    end

    CONV -->|"Customer/Supplier: retrieve, ingest"| KNOW
    CONV -.-|"Shared Kernel: SessionId = KnowledgeSpaceId"| KNOW
    CONV -->|"Customer/Supplier: stream, invoke"| GATE
    KNOW -->|"Customer/Supplier: embeddings"| GATE
    GATE -->|ACL| OLL
    GATE -->|ACL| OAI
    GATE -->|ACL| WX
    KNOW -->|Conformist| QD
    KNOW -->|ACL| WIKI
```

### Relationships

| From          | Pattern               | To                      | Notes                                                                                                                                           |
| ------------- | --------------------- | ----------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Conversation  | Customer/Supplier     | Knowledge               | Conversation asks for retrieval and, from the GUI, ingestion into the current session's knowledge space.                                        |
| Conversation  | Shared Kernel         | Knowledge               | Both use the same ID for a session and its knowledge space, so either side can find the other with no shared state.                             |
| Conversation  | Customer/Supplier     | Model Gateway           | Streams answers and, with the summary strategy, requests summaries.                                                                             |
| Knowledge     | Customer/Supplier     | Model Gateway           | Embeds chunks and questions. Today only Ollama provides embeddings.                                                                             |
| Model Gateway | Anti-Corruption Layer | Ollama, OpenAI, WatsonX | Translates parameter names (e.g. max tokens → `num_predict` for Ollama, repeat penalty → `frequency_penalty` for OpenAI), URLs and credentials. |
| Knowledge     | Conformist            | Qdrant                  | Uses Qdrant's collections and LangChain's Qdrant store as they are; a knowledge space is one collection.                                        |
| Knowledge     | Anti-Corruption Layer | Wikipedia               | A Wikipedia Source turns a page URL into plain text, picking the language edition from the URL.                                                 |
| All contexts  | Shared Kernel         | Configuration (`core/`) | One global settings object, read at start from `config.yaml` and `.env`.                                                                        |
