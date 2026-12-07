# Domain Events — Chatterpy

_Part of the [Chatterpy domain design](README.md)._

Chatterpy has no event mechanism yet. These events are the facts the domain produces; in 0.2.0 each one is visible only
as a state change and, for most, a log line. They are the natural hook for persistence (roadmap step 1) and for the
reactions between aggregates, such as deleting a knowledge space when its session is deleted.

| Event                   | Trigger                                                                       | Payload                                    | Consumers                                  |
| ----------------------- | ----------------------------------------------------------------------------- | ------------------------------------------ | ------------------------------------------ |
| `UserRegistered`        | RegisterUser                                                                  | userId, username                           | Log                                        |
| `SessionCreated`        | CreateSession                                                                 | sessionId, ownerId, knowledgeSpaceId       | Log; clients refresh the session list      |
| `KnowledgeSpaceCreated` | A session is created                                                          | knowledgeSpaceId, ownerId, embeddingModel  | Log                                        |
| `SessionRenamed`        | First non-empty question in a session with the default name, or RenameSession | sessionId, name                            | Log; session lists show the new name       |
| `SessionDeleted`        | DeleteSession                                                                 | sessionId, knowledgeSpaceId                | Log; Knowledge deletes the knowledge space |
| `ConversationCleared`   | ClearConversation                                                             | sessionId                                  | Log                                        |
| `QuestionAsked`         | AskQuestion                                                                   | sessionId, question                        | Log; the Answering service                 |
| `ContextRetrieved`      | AskQuestion, when RAG is enabled and chunks are found                         | sessionId, chunks                          | The prompt for this question only          |
| `AnswerCompleted`       | The chat model has finished streaming                                         | sessionId, answer                          | Conversation history; log                  |
| `HistorySummarised`     | A question with the summary strategy and more than four messages              | sessionId, summary                         | The prompt for this question only          |
| `SourceIngested`        | IngestSource                                                                  | knowledgeSpaceId, source, number of chunks | Log; message to the person                 |

In 0.2.0 there were also `WorkspaceOpened` and `SessionSwitched`. In the target architecture opening a client and
selecting a session are client actions, not domain events.

## Answering a Question

The main flow of the domain, across the bounded contexts. The client names the session; the backend holds no selection.

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant S as Session
    participant C as Conversation
    participant K as KnowledgeSpace
    participant G as Model Gateway

    User->>S: AskQuestion(sessionId, text)
    S->>S: check that User is the owner
    opt RAG enabled
        S->>K: Retrieve(question, top k)
        K->>G: embed question
        G-->>K: embedding
        K-->>S: closest chunks
    end
    S->>S: name Session if still default
    S->>C: add user message
    C->>C: apply MemoryPolicy
    opt summary strategy and more than 4 messages
        C->>G: summarise older messages
        G-->>C: summary
    end
    C-->>S: messages for the model, plus context for this question
    S->>G: stream answer
    loop while the model writes
        G-->>User: answer fragment
    end
    S->>C: add assistant message
```
