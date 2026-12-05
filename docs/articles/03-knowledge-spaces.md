# Lesson 13: Knowledge Spaces for Document Isolation

In this lesson we introduce the concept of **Knowledge Spaces** to provide document isolation between different chat sessions. Each session now has its own knowledge space with a dedicated vector collection in Qdrant, ensuring that documents uploaded in one session are not shared with others.

## New Features

### Knowledge Space Architecture

A **Knowledge Space** represents an isolated storage area for documents and their embeddings:

- **Unique ID**: Each knowledge space has a unique identifier, which is always the ID
  of the session that owns it (1 session = 1 knowledge space, by construction)
- **Collection Name**: Dedicated vector collection in Qdrant (format: `ks_{id}`)
- **Embedding Configuration**: Tracks the embedding provider and model used
- **Session Association**: Each session is linked to exactly one knowledge space
- **Document Isolation**: Documents uploaded in one session are not accessible from other sessions

Because the knowledge space ID is always the session ID, the target Qdrant collection
for a session can be derived deterministically by any process — including the
standalone DataWeave CLI — without needing any shared runtime state with the running
chatbot. This is what makes it possible to ingest documents into a specific session
from a separate CLI invocation (see below) and fixes the previous bug where the CLI
always wrote into one shared collection regardless of session.

### Key Components

#### KnowledgeSpace Class (`rag/knowledge_space.py`)

Represents a knowledge space with the following attributes:

- `id`: Unique identifier (UUID)
- `name`: Human-readable name
- `vector_collection_name`: Name of the Qdrant collection
- `embedding_provider`: The embedding provider used (e.g., "ollama", "openai")
- `embedding_model`: The embedding model used (e.g., "llama3.1:latest")
- `created_at`: Creation timestamp

#### Updated Session Class

Sessions now include:

- `knowledge_space_id`: Reference to the associated knowledge space
- Automatic knowledge space creation when a session is created

#### Updated SessionManager

- Automatically creates a knowledge space for each new session
- Manages the mapping between sessions and knowledge spaces
- Provides methods to retrieve knowledge spaces

#### Updated RAG Class

- Now accepts a `KnowledgeSpace` parameter
- Creates database connections to the specific collection for that knowledge space
- Ensures document isolation between sessions

#### Updated QdrantDatabase

- Supports multiple collections (one per knowledge space)
- Accepts an optional `collection_name` parameter
- Automatically creates collections as needed

### SessionManager Class

The `SessionManager` class manages multiple chat sessions and their knowledge spaces:

- Create new sessions with unique IDs and dedicated knowledge spaces
- Associate a human-readable name with each session
- Automatically derive the session name from the first user message
- Switch between sessions
- Delete sessions (with protection against deleting the last session)
- List all available sessions
- Track the current active session
- Retrieve knowledge spaces by ID

### CLI Commands

The text-based interface now supports the following commands:

- `/new` - Create a new session and switch to it
- `/list` - List all available sessions (current session marked with →)
- `/switch` - Switch to a different session (interactive selection)
- `/delete` - Delete a session (interactive selection with confirmation)
- `/clear` - Clear the current conversation history
- `quit` - Exit the application

### GUI Features

The Streamlit interface now includes:

- **Session sidebar**: Shows all sessions with the current one highlighted
- **Automatic session naming**: New sessions start as `Nuova chat` and are renamed from the first user message
- **New Session button**: Create a new session instantly
- **Session switching**: Click on any session to switch to it
- **Delete session**: Delete any session (except if it's the only one)
- **Clear Conversation**: Clears only the current session's history
- **Knowledge Base upload**: A sidebar section (shown when RAG is enabled) to upload
  one or more PDF files, or a Wikipedia page URL, directly into the **current
  session's** knowledge space. Uploads are additive, so a session can accumulate
  documents from multiple PDFs and multiple Wikipedia pages over time.

## How It Works

### Document Upload Flow

Documents can be ingested into a session's knowledge space in two ways:

- **From the GUI**: upload a PDF or paste a Wikipedia URL in the sidebar's "Knowledge
  Base" section — it is ingested into the currently active session.
- **From the DataWeave CLI**: run `datawaeve_app.py --session <session id> --pdf ...`
  (see below) to ingest into a specific session from a separate process.

In both cases the flow is the same:

1. The session's knowledge space ID (== the session ID) is used to derive the target collection
2. Documents are chunked and embedded
3. Embeddings are stored in the knowledge space's dedicated Qdrant collection (e.g., `ks_<session_id>`)
4. When the user asks questions, only documents from that session's collection are retrieved

### Session Isolation

- **Session A** → Knowledge Space A → Qdrant Collection `ks_a1b2c3...`
- **Session B** → Knowledge Space B → Qdrant Collection `ks_d4e5f6...`

Documents uploaded in Session A are completely isolated from Session B, ensuring privacy and preventing cross-contamination of knowledge bases.

## How to run the Chatbot

To run the chatbot in UI mode, type the following command:

```bash
cd lesson-13/src
streamlit run chatterpy_gui.py
```

To run the chatbot in text mode, type the following command:

```bash
cd lesson-13/src
python3 chatterpy_app.py
```

### CLI Usage Examples

```
you> /new
✓ Created and switched to new session: 12345678-1234-5678-1234-567812345678

you> /list
Sessions (2):
  → 12345678-1234-5678-1234-567812345678
    87654321-4321-8765-4321-876543218765

you> /switch
Available sessions:
  1. → 12345678-1234-5678-1234-567812345678
  2.   87654321-4321-8765-4321-876543218765
Enter session number to switch to (or press Enter to cancel): 2
✓ Switched to session: 87654321-4321-8765-4321-876543218765

you> /clear
✓ Conversation cleared

you> /delete
Available sessions:
  1.   12345678-1234-5678-1234-567812345678
  2. → 87654321-4321-8765-4321-876543218765
Enter session number to delete (or press Enter to cancel): 1
Delete session 12345678-1234-5678-1234-567812345678? (y/N): y
✓ Deleted session: 12345678-1234-5678-1234-567812345678
```

## How to run the DataWaeve CLI

The DataWeave CLI ingests documents into a **specific session's knowledge space**.
Since a session's Qdrant collection is derived from its ID (`ks_{session_id}`), the
CLI needs to know which session to target — get the session ID from the chatbot's
`/list` command (text mode) or from the sidebar (GUI mode), then pass it as
`--session`:

```bash
cd lesson-13/src
python3 datawaeve_app.py --session <session id> [--pdf <pdf file name>] [--wikipedia <wikipedia url>]
```

`--session` is required: this keeps ingestion explicit and prevents documents from
accidentally ending up in a shared collection instead of the intended session's.
`--pdf` and `--wikipedia` can each be repeated to ingest multiple files/pages in one
run, and running the command again later just adds more documents to the same
session — ingestion is additive.

## Architecture Changes

### Knowledge Space Integration

#### KnowledgeSpace Class (`rag/knowledge_space.py`)

- New class to represent isolated document storage areas
- Each knowledge space has a unique ID and dedicated Qdrant collection
- Tracks embedding provider and model configuration
- Provides serialization methods (`to_dict()`, `from_dict()`)

#### Session Class Updates

- Added `knowledge_space_id` property to link sessions with knowledge spaces
- Sessions are automatically associated with a knowledge space on creation
- Setter method allows updating the knowledge space association

#### SessionManager Updates

- Maintains a dictionary of knowledge spaces (`_knowledge_spaces`)
- Automatically creates a knowledge space for each new session
- Provides `get_knowledge_space()` and `get_current_knowledge_space()` methods
- Knowledge spaces persist as long as the session manager exists

#### RAG Class Updates

- Now accepts an optional `KnowledgeSpace` parameter in constructor
- Uses the knowledge space's collection name for database operations
- Provides `get_knowledge_space()` method to retrieve associated knowledge space

#### QdrantDatabase Updates

- Constructor now accepts optional `collection_name` parameter
- Supports multiple collections (one per knowledge space)
- Automatically creates collections as needed
- Each collection is isolated from others

#### ChatBOT Class Updates

- Maintains a cache of RAG instances per knowledge space (`_rag_instances`)
- New `_get_rag_for_session()` method creates/retrieves RAG for current session
- RAG instances are reused for the same knowledge space
- Each session uses its own RAG instance with isolated document storage

### Session Management

- Each session maintains its own conversation history
- Each session has a dedicated knowledge space for document storage
- Sessions are identified by UUID and also expose a display name
- New sessions start with the default name `Nuova chat`
- The first meaningful user message automatically becomes the session name
- The system always maintains at least one session
- Deleting the current session automatically switches to another available session
- Documents uploaded in one session are not accessible from other sessions
