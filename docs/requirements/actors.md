# Actors — Chatterpy

_Part of the [Chatterpy requirements](README.md)._

Chatterpy runs on one machine for one person. The two human actors are roles, and today the same person usually plays
both: they configure the chatbot as the Operator and then use it as the User.

| Actor                  | Description                                                                                                                                        | Type   |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | ------ |
| **User**               | Chats with the model through the CLI or the web GUI, manages sessions, and adds documents to a session from the GUI.                               | Human  |
| **Operator**           | Installs and starts Chatterpy, edits `config.yaml` and `.env`, imports documents with the DataWaeve CLI, and reads the logs.                       | Human  |
| **LLM provider**       | Generates the answers and, with the summary memory strategy, the conversation summaries. One of: Ollama, an OpenAI-compatible server, IBM WatsonX. | System |
| **Embedding provider** | Turns document chunks and questions into vectors for retrieval. Today only Ollama.                                                                 | System |
| **Vector store**       | Stores each session's document chunks and returns the chunks closest to a question. Qdrant, in local mode on the Operator's disk.                  | System |
| **Wikipedia**          | Supplies the text of the Wikipedia pages that users and operators import.                                                                          | System |
