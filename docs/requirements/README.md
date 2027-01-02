# Requirements — Chatterpy

_Last updated: 2027-01-02_

## Overview

Chatterpy is a local chatbot with Retrieval-Augmented Generation (RAG). It lets a single person talk to a large
language model through a command-line or web interface, keep several separate conversations (sessions), and ground
the answers of each session on its own set of documents (PDF files and Wikipedia pages). The model, its provider
(Ollama, OpenAI-compatible servers, IBM WatsonX) and the chatbot's behaviour are chosen in a configuration file,
without changing the code; each session can then choose its own model and behaviour.

This document describes what Chatterpy does today, during migration step 2 (sessions and documents kept in a local
database, settings of each session). It was first written from the Chatterpy 0.2.0 code and is kept in line with it; the
planned evolution is in the [roadmap](../ROADMAP.md).

## Contents

| Document                      | What it contains                                                   |
| ----------------------------- | ------------------------------------------------------------------ |
| [Actors](actors.md)           | Who and what interacts with Chatterpy                              |
| [Job stories](job-stories.md) | What each actor needs to do, with acceptance criteria (JS-001–027) |
| [Constraints](constraints.md) | Business constraints, non-functional requirements, out of scope    |

## Summary

| Item                 | Count                           |
| -------------------- | ------------------------------- |
| Actors               | 6 (2 human, 4 external systems) |
| Job stories          | 27 (16 User, 11 Operator)       |
| Acceptance criteria  | 110                             |
| Business constraints | 10                              |
| Known limitations    | 16                              |

## Known Limitations

Behaviours found in the code that differ from what the job stories describe, or that limit them. Each one is a
candidate for a fix or a roadmap item.

1. **RAG context accumulates in the history.** On every question with retrieved context, the context is stored in
   the conversation as an extra system message. With the buffer policy, all past contexts are sent to the model
   again on every turn, so the prompt grows quickly (JS-002, JS-011). _Fixed in migration step 0.6: the context is
   sent with the current question only._
2. **DataWaeve only works before the first question.** The local vector store accepts one process at a time. The
   chatbot takes it as soon as a session retrieves or ingests documents, and keeps it until it exits. Session IDs
   are lost when the chatbot exits, so ingesting with DataWaeve into a session of a running chatbot only works
   before that chatbot has used RAG (JS-018). _Eased in migration step 1: sessions are kept in the database, so
   DataWaeve can ingest into any session while the chatbot is stopped; while it runs, the lock remains until step 3._
3. **DataWaeve does not check the session ID.** Any value of `--session` is accepted and creates a new, unreachable
   knowledge space if it does not match a live session (JS-018). _Fixed in migration step 1: DataWaeve refuses a
   session that does not exist._
4. **Deleted sessions leave their documents on disk.** Deleting a session does not remove its knowledge space from
   the vector store, and nothing can reach it afterwards (JS-008). _Fixed in migration step 0.7: the knowledge space
   and its collection are deleted with the session._
5. **Re-ingesting duplicates content.** Ingesting the same document twice stores its chunks twice, which skews
   retrieval (JS-009, JS-010, JS-018). _Fixed in migration step 1: the same file, even renamed, or the same page,
   whatever the spelling of its URL, is refused; a document whose ingestion failed can be added again._
6. **No list of a session's documents.** The user cannot see or remove what has been ingested into a session.
   _Half fixed in migration step 1: the CLI (`/sources`) and the GUI list a session's documents with their status;
   removing one comes with the RAG API (step 3)._
7. **Default session name is in Italian.** New sessions are called "Nuova chat" while the rest of the interface is in
   English (JS-005). _Decided: names follow the language of the conversation. The name from the first message already
   does; the default, before any message, is in the language of the interface. Fixed in migration step 2: the default
   is "New chat", and the sessions still called "Nuova chat" are renamed when the database is upgraded._
8. **The GUI deletes without confirmation.** The CLI asks for confirmation before deleting a session; the GUI does
   not (JS-008).
9. **Provider errors stop the CLI.** If the model provider is unreachable or fails during an answer, the CLI exits
   with a stack trace, and the question stays in the history without an answer (JS-001).
10. **The CLI does not release the vector store on exit.** The cleanup code on exit refers to an attribute that no
    longer exists, so it never runs; the operating system releases the lock when the process ends. _Fixed in
    migration step 0.3: the CLI closes the retrieval service on exit._
11. **The summary memory calls the model on every turn.** Once the history has more than four messages, every
    question triggers an extra call to summarise the older messages, in English (JS-016).
12. **Retrieval runs on every question, with the question as it is.** With RAG enabled, every question, even a
    greeting, adds the `top_k_chunks` closest chunks to the prompt, however far they are from it. The search uses the
    question alone, without the history, so a follow-up such as "and when was he born?" finds nothing useful
    (JS-011). _Half fixed in migration step 2: only the chunks with a similarity score at or above
    `rag.min_relevance_score` are used, so most greetings and unrelated questions get no context. The scores of the two
    kinds of question overlap: a very short message can still get some, and a request that names nothing in the
    document, such as "summarise the document", can get none. The search still ignores the history; that is left to
    step 6._
13. **No memory policy knows the model's context limit.** The policies count messages, not tokens: buffer sends the
    whole history, window the last exchanges however long they are, and nothing accounts for the system message, the
    retrieved context or the room the answer needs. A long conversation can exceed the model's context: Ollama then
    drops the start of the prompt without warning, OpenAI-compatible servers refuse the request (JS-002, JS-016).
14. **An interrupted ingestion blocks its document.** If the process is stopped while it ingests a document (killed,
    or a crash), the document stays "being ingested" and cannot be added again to that session (JS-009, JS-018,
    JS-024). Step 3 turns ingestion into background jobs, whose stale runs can be detected.
15. **A change made from another window while an answer is being written is lost.** When the answer ends, its session is
    saved as it was when the question was sent. If in the meantime another window (the CLI, or a browser tab) changed a
    setting of that session or cleared its conversation, the change is undone, although that window confirmed it. Made
    again after the answer, it stays (JS-003, JS-023, JS-027).
16. **Using the GUI while it writes an answer interrupts the answer.** Streamlit starts the page again at every click or
    change, in the sidebar too: the answer stops, and neither it nor its question is kept in the history. A setting changed
    this way is kept (JS-001, JS-027).

## Open Questions

_None at the moment._

## Change Log

| Version | Date       | Change                                                                                                                                                                                                                                                |
| ------- | ---------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0.1     | 2026-12-05 | Initial requirements, reverse-engineered from Chatterpy 0.2.0                                                                                                                                                                                         |
| 0.2     | 2026-12-11 | Known limitation 12: retrieval on every question                                                                                                                                                                                                      |
| 0.3     | 2026-12-12 | Known limitation 1 fixed by migration step 0.6                                                                                                                                                                                                        |
| 0.4     | 2026-12-12 | Known limitation 13: no policy knows the model's context limit                                                                                                                                                                                        |
| 0.5     | 2026-12-12 | "Memory strategy" becomes "memory policy", as in the domain design                                                                                                                                                                                    |
| 0.6     | 2026-12-12 | Known limitations 4 and 10 fixed; JS-008: the last session can be deleted, and a new one is created                                                                                                                                                   |
| 0.7     | 2026-12-12 | JS-020: RAG is enabled by default                                                                                                                                                                                                                     |
| 0.8     | 2026-12-12 | Known limitations 3 and 5 fixed, 2 eased and 6 half fixed by migration step 1; JS-018, JS-019                                                                                                                                                         |
| 0.9     | 2027-01-01 | Aligned with the code after migration step 1: JS-023–025 added; JS-002, 004, 008–011, 013, 018, 020 and constraints 1, 4, 5, 7–9 updated; durability requirement; known limitation 14; two open questions settled                                     |
| 1.0     | 2027-01-01 | Known limitation 12 half fixed by the relevance threshold of migration step 2; JS-011 and JS-020: an unrelated question gets no context                                                                                                               |
| 1.1     | 2027-01-01 | Open questions settled: session names follow the language of the conversation, the default becomes "New chat" (known limitation 7); the CLI adds documents too (lesson 14, #3)                                                                        |
| 1.2     | 2027-01-01 | Known limitation 7 fixed: the default session name is "New chat" (JS-005); JS-026: documents added from the CLI with `/add`; JS-018, JS-020, JS-024, constraints 3 and 7 and the localisation requirement updated                                     |
| 1.3     | 2027-01-01 | JS-027: settings of each session, changed from the CLI; JS-011, JS-014, JS-015, JS-017, JS-020, constraints 5, 7 and 10 and the portability and isolation requirements updated; per-session settings no longer out of scope, except the memory policy |
| 1.4     | 2027-01-02 | JS-027: every decoding parameter can be changed for a session, not only the temperature; JS-015: a wrong value, and a parameter the provider does not have; constraint 10 and out of scope updated                                                    |
| 1.5     | 2027-01-02 | Known limitation 15: a change made from another window while an answer is being written is lost; JS-027: `/model <number>`, and a setting set to the value it already has is kept too                                                                 |
| 1.6     | 2027-01-02 | JS-027 in the GUI too: the settings of the current session in the sidebar; JS-013; no longer out of scope; known limitation 16: using the GUI while it writes an answer interrupts the answer                                                         |
