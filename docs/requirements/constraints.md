# Constraints — Chatterpy

_Part of the [Chatterpy requirements](README.md)._

## Business Constraints

1. **One session at least.** The chatbot always has at least one session, and each interface has one current session.
   Deleting the last session creates a new, empty one.
2. **One knowledge space per session.** Each session has exactly one knowledge space, created with it and identified by
   the same ID. Documents are never shared between sessions.
3. **Every import targets a session.** Documents are always imported into a specific session: the current one in the
   CLI (`/add`) and the GUI, the one named with `--session` in DataWaeve. There is no shared collection for imports.
4. **Imports only add, once.** Ingesting documents adds to a session's knowledge space; nothing removes or replaces
   documents, except deleting the session. A document already in the session (the same file, or the same page) is not
   added again, unless its earlier ingestion failed.
5. **Sessions survive a restart.** Sessions, their histories, their names, their settings and the list of their documents are kept in
   a local database; the document chunks are kept in the vector store. Both stay on disk when Chatterpy stops.
6. **One process on the vector store.** The local vector store can be used by only one process at a time, so DataWaeve
   cannot import while a chatbot is using it.
7. **RAG is on by default.** Retrieval and document imports, from the CLI, the GUI or DataWaeve, happen unless RAG is disabled
   in the configuration. Where it is enabled, a session can still turn retrieval off for itself.
8. **Supported sources.** Documents can be PDF files and Wikipedia pages in any language edition. A folder of PDF files
   (not recursive) is imported as one document per file.
9. **Configuration is read at start.** Changes to `config.yaml` or `.env` take effect at the next start. Both are
   looked up in the project root; `CHATTERPY_CONFIG` can name another configuration file.
10. **The configuration gives the defaults, the session decides.** A new session copies the model, temperature and system
    message of `config.yaml` and keeps them. A session can only use the models that `config.yaml` describes.

## Non-Functional Requirements

| Category       | Requirement                                                                                                                                                                                                                                                                                                                                     |
| -------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Deployment     | Runs on a single machine, started by the Operator; Python 3.11 or 3.12. No server, no installation beyond the Python environment.                                                                                                                                                                                                               |
| Privacy        | With Ollama for both chat and embeddings, conversations and documents never leave the machine; only Wikipedia imports use the internet, and the first import of a document downloads the tokenizer that splits it, kept in `~/.chatterpy/tiktoken`. With OpenAI or WatsonX, questions, history and retrieved context are sent to that provider. |
| Responsiveness | Answers are streamed as they are generated, in both interfaces. No numeric target is set.                                                                                                                                                                                                                                                       |
| Portability    | Changing the LLM provider, model, memory policy or RAG settings requires only configuration changes; changing the model of a session requires no restart.                                                                                                                                                                                       |
| Security       | There is no authentication: whoever can open the CLI or the GUI uses every session. API keys are kept in `.env`, separate from the configuration.                                                                                                                                                                                               |
| Observability  | Rotating, compressed log files for the chatbot and DataWaeve, with configurable level.                                                                                                                                                                                                                                                          |
| Localisation   | The interface is in English, and so is the default name of a session. The conversation can be in any language the model supports; the name a session takes from its first message is in that language; summaries made by the summary policy are in English.                                                                                     |
| Isolation      | Sessions are isolated from each other: history, name, documents and settings. All interfaces (CLI, every GUI browser tab) share the same sessions; each chooses its own current session.                                                                                                                                                        |
| Durability     | Sessions, messages and the list of documents survive a restart, in a local database file; its schema is upgraded at start without losing data.                                                                                                                                                                                                  |

## Out of Scope

These are not part of Chatterpy today. Most are planned in the [roadmap](../ROADMAP.md).

- Users, login, authorization and tenancy.
- Backend APIs separate from the interfaces.
- A memory policy, or decoding parameters other than the temperature, chosen per session.
- Changing the settings of a session from the GUI (lesson 14, #11).
- A production-style chat interface.
- Removing or replacing a single document in a knowledge space (listing them is JS-024).
- Renaming a session by hand. The application service can already do it; no interface offers it yet (roadmap step 3,
  API).
- Embedding providers other than Ollama.
- Document formats other than PDF and Wikipedia pages.
