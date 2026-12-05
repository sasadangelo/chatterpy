# Domain Events — Chatterpy

_Part of the [Chatterpy domain design](README.md)._

Chatterpy has no event mechanism yet. These events are the facts the domain produces; today each one is visible only
as a state change and, for most, a log line. They are the natural hook for persistence (roadmap step 1).

| Event                   | Trigger                                                          | Payload                                       | Consumers today                          |
| ----------------------- | ---------------------------------------------------------------- | --------------------------------------------- | ---------------------------------------- |
| `WorkspaceOpened`       | The CLI starts or a browser tab opens                            | first sessionId                               | Log                                      |
| `SessionCreated`        | CreateSession, or opening a workspace                            | sessionId, knowledgeSpaceId                   | Log; GUI refreshes the session list      |
| `KnowledgeSpaceCreated` | A session is created                                             | knowledgeSpaceId, embeddingModel              | Log                                      |
| `SessionSwitched`       | SwitchSession                                                    | sessionId                                     | Log; GUI shows the session's history     |
| `SessionRenamed`        | First non-empty question in a session with the default name      | sessionId, name                               | Log; session lists show the new name     |
| `SessionDeleted`        | DeleteSession                                                    | sessionId, new currentSessionId if it changed | Log; CLI reports the new current session |
| `ConversationCleared`   | ClearConversation                                                | sessionId                                     | Log                                      |
| `QuestionAsked`         | AskQuestion                                                      | sessionId, question                           | Log (CLI); the Answering service         |
| `ContextRetrieved`      | AskQuestion, when RAG is enabled and chunks are found            | sessionId, chunks                             | Conversation history                     |
| `AnswerCompleted`       | The chat model has finished streaming                            | sessionId, answer                             | Conversation history; log (CLI)          |
| `HistorySummarised`     | A question with the summary strategy and more than four messages | sessionId, summary                            | The prompt for this question only        |
| `SourceIngested`        | IngestSource, from the GUI or DataWaeve                          | knowledgeSpaceId, source, number of chunks    | Log; message to the person               |

## Answering a Question

The main flow of the domain, across the three bounded contexts.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant W as Workspace
    participant C as Conversation
    participant K as KnowledgeSpace
    participant G as Model Gateway

    User->>W: AskQuestion(text)
    W->>W: find current Session
    opt RAG enabled
        W->>K: Retrieve(question, top k)
        K->>G: embed question
        G-->>K: embedding
        K-->>W: RetrievedContext
        W->>C: add Context message
    end
    W->>W: name Session if still default
    W->>C: add Question message
    C->>C: apply MemoryPolicy
    opt summary strategy and more than 4 messages
        C->>G: summarise older messages
        G-->>C: summary
    end
    C-->>W: messages for the model
    W->>G: stream answer
    loop while the model writes
        G-->>User: answer fragment
    end
    W->>C: add Answer message
```
