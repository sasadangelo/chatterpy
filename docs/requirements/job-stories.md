# Job Stories — Chatterpy

_Part of the [Chatterpy requirements](README.md)._

Each story is numbered `JS-NNN`. Where the code does not yet fully meet a story, the notes point to the
[known limitations](README.md#known-limitations).

## Actor: User

### JS-001 — Ask a question and read the answer as it is written

**When** I have a question for the model, **I want to** type it in the CLI or the GUI and see the answer appear
while it is being generated, **so that** I do not wait in front of an empty screen for long answers.

**Acceptance criteria:**

- **Given** the chatbot is running, **When** I send a question, **Then** the answer is shown progressively, word by
  word, as the model produces it.
- **Given** the answer has finished, **When** I look at the conversation, **Then** both my question and the complete
  answer are part of the current session's history.
- **Given** the GUI, **When** an answer is being written, **Then** a cursor at its end shows that it is still in
  progress, and disappears when the answer is complete.

**Edge cases / notes:**

- If the provider is unreachable, the CLI stops with an error (known limitation 9).

### JS-002 — Continue a conversation with context

**When** I ask a follow-up question, **I want to** the model to remember what we said earlier in the same session,
**so that** I do not have to repeat myself.

**Acceptance criteria:**

- **Given** a session with earlier exchanges, **When** I ask a follow-up that refers to them, **Then** the model
  receives the system message and the earlier conversation, as kept by the configured memory policy (JS-016).
- **Given** two sessions, **When** I ask a question in one, **Then** the history of the other session is not sent to
  the model.

**Edge cases / notes:**

- Retrieved RAG context is also kept in the history (known limitation 1).

### JS-003 — Clear the current conversation

**When** a conversation has drifted or grown too long, **I want to** clear it, **so that** I can start again in the
same session without the old context.

**Acceptance criteria:**

- **Given** a session with messages, **When** I run `/clear` in the CLI or press "Clear Conversation" in the GUI,
  **Then** its history is empty and the next question is answered without the earlier messages.
- **Given** I clear a conversation, **When** I check the session, **Then** the system message still applies, and the
  session keeps its name and its documents.
- **Given** several sessions, **When** I clear one, **Then** the others are unchanged.

### JS-004 — Start a new session

**When** I want to talk about a different topic, **I want to** open a new session, **so that** the new conversation
and its documents stay separate from the others.

**Acceptance criteria:**

- **Given** the chatbot has just started, **When** I look at the sessions, **Then** there is exactly one session and
  it is the current one.
- **Given** the chatbot is running, **When** I run `/new` in the CLI or press "New Session" in the GUI, **Then** a
  session with a new unique ID and an empty history is created and becomes the current one.
- **Given** a new session, **When** I ask a question, **Then** only the documents ingested into that session are used
  for retrieval; it starts with none.

### JS-005 — Recognise sessions by name

**When** I have several sessions, **I want to** each one to be named after what it is about, **so that** I can find
the one I need without reading IDs.

**Acceptance criteria:**

- **Given** a new session, **When** I have not written anything yet, **Then** it has a default name.
- **Given** a session with the default name, **When** I send my first message, **Then** the session takes the first
  40 characters of that message as its name, with whitespace normalised, trailing punctuation removed, and "..."
  added if the message was longer.
- **Given** a session that already has a name from a message, **When** I send further messages or clear the
  conversation, **Then** its name does not change.

**Edge cases / notes:**

- The default name is "Nuova chat" (known limitation 7).

### JS-006 — See all sessions and which one is current

**When** I have several sessions, **I want to** list them and see which one I am in, **so that** I know where my next
question will go.

**Acceptance criteria:**

- **Given** several sessions, **When** I run `/list` in the CLI, **Then** I see how many sessions there are and, for
  each, its name and ID, with the current one marked.
- **Given** the GUI, **When** I look at the sidebar, **Then** I see the current session's name and short ID, and the
  list of all sessions with the current one marked; hovering a session shows its full ID.

### JS-007 — Switch to another session

**When** I want to go back to an earlier conversation, **I want to** switch to its session, **so that** I continue it
with its own history and documents.

**Acceptance criteria:**

- **Given** several sessions, **When** I run `/switch` in the CLI and enter the number of a session, **Then** it
  becomes the current session.
- **Given** the GUI, **When** I click a session in the sidebar, **Then** it becomes the current session and its
  history is shown.
- **Given** the CLI switch prompt, **When** I enter a number out of range or text, **Then** I get an error and the
  current session does not change; **When** I press Enter without a number, **Then** nothing happens.

### JS-008 — Delete a session

**When** I no longer need a conversation, **I want to** delete its session, **so that** the session list only shows
what I use.

**Acceptance criteria:**

- **Given** several sessions, **When** I run `/delete` in the CLI, choose a session and confirm with `y`, **Then** the
  session is removed; any other answer to the confirmation keeps it.
- **Given** the GUI, **When** I press the bin icon next to a session, **Then** the session is removed.
- **Given** I delete the current session, **When** the deletion completes, **Then** another existing session becomes
  current and the CLI tells me which one.
- **Given** only one session is left, **When** I delete it, **Then** it is removed and a new, empty session is created
  and becomes current.
- **Given** a session with documents, **When** I delete it, **Then** its documents are deleted too.

**Edge cases / notes:**

- The GUI does not ask for confirmation (known limitation 8).
- Until migration step 0.7 the last session could not be deleted, and a deleted session's documents stayed on disk
  (known limitation 4).

### JS-009 — Add PDF files to the current session (GUI)

**When** I want the model to answer from my own documents, **I want to** upload one or more PDF files into the current
session, **so that** the following answers in that session can use their content.

**Acceptance criteria:**

- **Given** RAG is enabled, **When** I select one or more PDF files in the GUI sidebar and press "Ingest PDF(s)",
  **Then** each file's text is split into chunks and stored in the current session's knowledge space, and for each
  file I see how many chunks were stored.
- **Given** a PDF with no extractable text, **When** I ingest it, **Then** I see an error for that file and nothing is
  stored for it.
- **Given** a session that already has documents, **When** I ingest more, **Then** they are added to the existing ones.
- **Given** RAG is disabled, **When** I open the sidebar, **Then** there are no upload controls, only a note on how to
  enable RAG.

**Edge cases / notes:**

- The same file ingested twice is stored twice (known limitation 5).

### JS-010 — Add a Wikipedia page to the current session (GUI)

**When** a topic is covered by Wikipedia, **I want to** ingest the page by its URL into the current session, **so
that** the answers in that session can use its content.

**Acceptance criteria:**

- **Given** RAG is enabled, **When** I enter a Wikipedia page URL and press "Ingest Wikipedia Page", **Then** the
  page's text, in the language edition given by the URL, is stored in the current session's knowledge space, and I
  see how many chunks were stored.
- **Given** a URL that is not a Wikipedia page, **When** I try to ingest it, **Then** I get an "Invalid Wikipedia URL"
  error and nothing is stored.
- **Given** a Wikipedia URL for a page that does not exist, **When** I ingest it, **Then** I get an error that no
  content could be extracted.

### JS-011 — Get answers grounded on the session's documents

**When** I ask about something contained in the documents of the current session, **I want to** the answer to use
them, **so that** I get answers about my material and not only the model's general knowledge.

**Acceptance criteria:**

- **Given** RAG is enabled and the current session has documents, **When** I ask a question, **Then** the chunks most
  similar to the question (up to the configured number) are given to the model as context for its answer.
- **Given** two sessions where only the first has a document, **When** I ask the same question about it in each,
  **Then** only the first session's answer can use that document.
- **Given** RAG is enabled and the session has no documents, or RAG is disabled, **When** I ask a question, **Then**
  the model answers without any retrieved context.
- **Given** retrieved context, **When** I look at the conversation in the GUI, **Then** the context itself is not
  shown; only my question and the answer are.

### JS-012 — Leave the CLI

**When** I have finished, **I want to** exit the CLI cleanly, **so that** I return to the shell.

**Acceptance criteria:**

- **Given** the CLI prompt, **When** I type `quit` (in any letter case) or press Ctrl-D, **Then** the CLI prints "Bye."
  and exits.
- **Given** the CLI prompt, **When** I type a message starting with `/` that is not a known command, **Then** I see an
  error with the list of available commands, and nothing is sent to the model.

## Actor: Operator

### JS-013 — Start Chatterpy in the interface I prefer

**When** I want to use the chatbot, **I want to** start it either in the terminal or as a web page, **so that** I can
pick the interface that fits the moment.

**Acceptance criteria:**

- **Given** the configuration is valid, **When** I start the text mode, **Then** the CLI shows a welcome message, the
  current session ID and the list of commands, and waits for input.
- **Given** the configuration is valid, **When** I start the GUI mode, **Then** a web page opens with the chat area and
  a sidebar for sessions and the knowledge base.
- **Given** two browser tabs open on the GUI, **When** I use them, **Then** each tab has its own independent set of
  sessions.

### JS-014 — Choose the model and its provider

**When** I want to use a different model or provider, **I want to** set it in the configuration file, **so that** I
can switch without changing code.

**Acceptance criteria:**

- **Given** `config.yaml`, **When** I set the protocol to `ollama`, `openai` or `watsonx` with its API URL and model
  name, **Then** at the next start the chatbot answers with that model.
- **Given** the `openai` protocol, **When** I set the URL of any OpenAI-compatible server, **Then** the chatbot uses
  that server.
- **Given** an unsupported protocol name, **When** I start the chatbot, **Then** it refuses to start with a
  configuration error.

### JS-015 — Tune how the model generates text

**When** I want answers that are more or less creative, longer or shorter, **I want to** set the decoding parameters
in the configuration, **so that** I control the model's output.

**Acceptance criteria:**

- **Given** `config.yaml`, **When** I set temperature, maximum tokens, top-k, top-p, repeat penalty or context size,
  **Then** the chatbot passes them to the provider, translated into the provider's own parameter names where they
  differ.
- **Given** a parameter left out, **When** the chatbot starts, **Then** the provider's default is used.

### JS-016 — Choose how much conversation the model remembers

**When** conversations get long, **I want to** choose a memory policy, **so that** I balance the context the model
sees against the size of the prompt.

**Acceptance criteria:**

- **Given** the `buffer` policy, **When** a question is sent, **Then** the model receives the system message and the
  whole history.
- **Given** the `window` policy with size N (10 if not set), **When** a question is sent, **Then** the model receives
  the system message and at most the last N exchanges, starting from one of my messages.
- **Given** the `summary` policy, **When** the history has more than four messages, **Then** the model receives the
  system message, a summary of the older messages and the last exchange; with four messages or fewer it receives
  the whole history.
- **Given** an unknown policy name, **When** the chatbot starts, **Then** it refuses to start with a configuration
  error.

### JS-017 — Set the assistant's instructions

**When** I want the assistant to behave in a certain way, **I want to** write its system message in the
configuration, **so that** every session follows the same instructions.

**Acceptance criteria:**

- **Given** a system message in `config.yaml`, **When** any session sends a question, **Then** that message is the
  first instruction the model receives.
- **Given** I clear a conversation, **When** I ask the next question, **Then** the system message still applies.

### JS-018 — Import PDF files into a session from the command line

**When** I have many PDF files or a folder of them, **I want to** import them into a session with the DataWaeve CLI,
**so that** I do not have to upload them one by one in the GUI.

**Acceptance criteria:**

- **Given** a session ID, **When** I run DataWaeve with `--session <ID>` and one or more `--pdf` options, each a file or
  a folder, **Then** each PDF file is chunked and stored in that session's knowledge space as a document of its own,
  and the number of chunks stored for each is printed.
- **Given** a session ID that does not exist, **When** I run DataWaeve, **Then** it refuses to run and says where to
  find the ID.
- **Given** a PDF file already in the session, even with another name, **When** I run DataWaeve, **Then** it reports
  the file as already there and stores nothing for it.
- **Given** a path that does not exist or is not a PDF, or a folder with no PDF files, **When** I run DataWaeve,
  **Then** it reports the problem for that path and goes on with the others.
- **Given** no `--session`, **When** I run DataWaeve, **Then** it refuses to run, so documents never go into a shared
  collection.
- **Given** a chatbot process is holding the vector store, **When** I run DataWaeve, **Then** it exits with an error
  that explains to stop that process first.

**Edge cases / notes:**

- See known limitation 2.
- DataWaeve exits with an error when a document could not be added.
- Without any `--pdf` or `--wikipedia`, DataWaeve prints its help and exits.

### JS-019 — Import Wikipedia pages into a session from the command line

**When** I want several Wikipedia pages in a session, **I want to** pass their URLs to the DataWaeve CLI, **so that**
they are imported in one run.

**Acceptance criteria:**

- **Given** a session ID, **When** I run DataWaeve with one or more `--wikipedia` URLs, **Then** each valid page is
  stored in that session's knowledge space.
- **Given** an invalid Wikipedia URL among others, **When** I run DataWaeve, **Then** it reports that URL as invalid and
  imports the valid ones.
- **Given** both `--pdf` and `--wikipedia` options, **When** I run DataWaeve, **Then** all the sources are imported in
  the same run.
- **Given** a page already in the session, **When** I run DataWaeve with its URL, even spelled differently (mobile
  site, encoded title, fragment), **Then** it reports the page as already there.

### JS-020 — Configure retrieval

**When** I want answers grounded on documents, **I want to** tune how documents are split and retrieved, or turn RAG
off, **so that** I control the quality of the context given to the model.

**Acceptance criteria:**

- **Given** a configuration without `rag.enabled`, **When** the chatbot runs, **Then** RAG is enabled.
- **Given** `rag.enabled: false`, **When** the chatbot runs, **Then** no retrieval happens and no document can be added
  from the GUI.
- **Given** RAG settings, **When** documents are ingested, **Then** they are split into chunks of the configured size
  and overlap, and embedded with the configured embedding model.
- **Given** RAG settings, **When** a question is asked, **Then** at most the configured number of chunks is retrieved,
  ranked with the configured distance function.
- **Given** the vector store folder does not exist, **When** the chatbot first needs it, **Then** it is created; if the
  path exists but is a file, the chatbot reports an error.

**Edge cases / notes:**

- The embedding vector size must match the embedding model; changing model requires re-ingesting documents into new
  sessions.

### JS-021 — Keep provider credentials out of the configuration

**When** I use a cloud provider, **I want to** put its API key in a separate `.env` file, **so that** secrets are not
in `config.yaml`.

**Acceptance criteria:**

- **Given** `OPENAI_API_KEY` or `WATSONX_APIKEY` in `.env`, **When** the chatbot or DataWaeve starts, **Then** the
  corresponding provider is authenticated with that key.
- **Given** the `watsonx` protocol, **When** I set `project_id` in `config.yaml`, **Then** the requests are made for
  that WatsonX project.

### JS-022 — Inspect what happened

**When** something goes wrong or I want to see what the model received, **I want to** read log files, **so that** I can
diagnose problems without a debugger.

**Acceptance criteria:**

- **Given** the log settings, **When** the chatbot runs, **Then** it writes to the configured file with the configured
  level, rotation, retention and compression, and also to the console if enabled.
- **Given** DataWaeve, **When** it runs, **Then** it writes to its own log file with its own settings.
- **Given** the DEBUG level, **When** a question is sent, **Then** the log lists the messages sent to the model, each
  truncated for readability.
- **Given** the CLI at INFO level, **When** I chat, **Then** my messages and the answers are written to the log.
