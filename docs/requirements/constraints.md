# Constraints — Chatterpy

_Part of the [Chatterpy requirements](README.md)._

## Business Constraints

1. **One session at least.** The chatbot always has at least one session, and one is always the current session. The
   last session cannot be deleted.
2. **One knowledge space per session.** Each session has exactly one knowledge space, created with it and identified by
   the same ID. Documents are never shared between sessions.
3. **Every import targets a session.** Documents are always imported into a specific session: the current one in the
   GUI, the one named with `--session` in DataWaeve. There is no shared collection for imports.
4. **Imports only add.** Ingesting documents adds to a session's knowledge space; nothing removes or replaces documents.
5. **Sessions live as long as the process.** Sessions, their histories and their names exist only while the chatbot
   runs. Documents in the vector store remain on disk after it stops.
6. **One process on the vector store.** The local vector store can be used by only one process at a time, so DataWaeve
   cannot import while a chatbot is using it.
7. **RAG is opt-in.** Retrieval and document upload from the GUI happen only when RAG is enabled in the configuration.
8. **Supported sources.** Documents can be PDF files (or folders of them, not recursive) and Wikipedia pages in any
   language edition.
9. **Configuration is read at start.** Changes to `config.yaml` or `.env` take effect at the next start. The
   configuration file is looked up in the folder Chatterpy is started from.

## Non-Functional Requirements

| Category       | Requirement                                                                                                                                                                                                                         |
| -------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Deployment     | Runs on a single machine, started by the Operator; Python 3.11 or 3.12. No server, no installation beyond the Python environment.                                                                                                   |
| Privacy        | With Ollama for both chat and embeddings, conversations and documents never leave the machine; only Wikipedia imports use the internet. With OpenAI or WatsonX, questions, history and retrieved context are sent to that provider. |
| Responsiveness | Answers are streamed as they are generated, in both interfaces. No numeric target is set.                                                                                                                                           |
| Portability    | Changing the LLM provider, model, memory strategy or RAG settings requires only configuration changes.                                                                                                                              |
| Security       | There is no authentication: whoever can open the CLI or the GUI uses every session. API keys are kept in `.env`, separate from the configuration.                                                                                   |
| Observability  | Rotating, compressed log files for the chatbot and DataWaeve, with configurable level.                                                                                                                                              |
| Localisation   | The interface is in English. The conversation can be in any language the model supports; summaries made by the summary strategy are in English.                                                                                     |
| Isolation      | Sessions are isolated from each other: history, name and documents. GUI browser tabs are isolated from each other.                                                                                                                  |

## Out of Scope

These are not part of Chatterpy 0.2.0. Most are planned in the [roadmap](../ROADMAP.md).

- Saving sessions and conversations across restarts.
- Users, login, authorization and tenancy.
- Backend APIs separate from the interfaces.
- Per-session settings (model, system message, memory strategy chosen per session).
- A production-style chat interface.
- Listing, removing or replacing documents in a knowledge space.
- Renaming a session by hand.
- Embedding providers other than Ollama.
- Document formats other than PDF and Wikipedia pages.
