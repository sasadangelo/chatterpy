# Domain Events — Chatterpy

_Part of the [Chatterpy domain design](README.md)._

Chatterpy has no event mechanism yet. These events are the facts the domain produces; each one is visible as a state
change, saved in the database since roadmap step 1, and for most as a log line. They are the natural hook for the
reactions between aggregates, such as deleting a knowledge space when its session is deleted.

| Event                    | Trigger                                                                              | Payload                                      | Consumers                                                     |
| ------------------------ | ------------------------------------------------------------------------------------ | -------------------------------------------- | ------------------------------------------------------------- |
| `UserRegistered`         | RegisterUser                                                                         | userId, username                             | Log                                                           |
| `SessionCreated`         | CreateSession                                                                        | sessionId, ownerId, knowledgeSpaceId         | Log; clients refresh the session list                         |
| `KnowledgeSpaceCreated`  | A session is created                                                                 | knowledgeSpaceId, ownerId, embeddingModel    | Log                                                           |
| `SessionRenamed`         | First non-empty question in a session with the default name, or RenameSession        | sessionId, name                              | Log; session lists show the new name                          |
| `SessionSettingsChanged` | ChangeSettings: model, temperature, system message or RAG                            | sessionId, settings                          | Log; the next question of the session                         |
| `SessionDeleted`         | DeleteSession                                                                        | sessionId, knowledgeSpaceId                  | Log; Knowledge deletes the knowledge space                    |
| `KnowledgeSpaceDeleted`  | A reaction to `SessionDeleted`                                                       | knowledgeSpaceId                             | Knowledge deletes its sources and its vector store collection |
| `ConversationCleared`    | ClearConversation                                                                    | sessionId                                    | Log                                                           |
| `QuestionAsked`          | AskQuestion                                                                          | sessionId, question                          | Log; the Answering service                                    |
| `ContextRetrieved`       | AskQuestion, when RAG is enabled, for the session too, and relevant chunks are found | sessionId, chunks                            | The prompt for this question only                             |
| `AnswerCompleted`        | The chat model has finished streaming                                                | sessionId, answer                            | Conversation history; log                                     |
| `HistorySummarised`      | A question with the summary policy and more than four messages                       | sessionId, summary                           | The prompt for this question only                             |
| `SourceAdded`            | IngestSource, when the document is not a duplicate                                   | knowledgeSpaceId, sourceId, kind, name       | Log; document lists show it as being ingested                 |
| `SourceIngested`         | The chunks of a source are stored                                                    | knowledgeSpaceId, sourceId, number of chunks | Log; message to the person; the source is ready               |
| `SourceIngestionFailed`  | No text could be extracted, or loading or storing failed                             | knowledgeSpaceId, sourceId, error            | Log; message to the person; the document can be added again   |

A duplicate document is not an event: IngestSource is refused, and nothing changes. In 0.2.0 there were also
`WorkspaceOpened` and `SessionSwitched`. In the target architecture opening a client and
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
    S->>G: chat model of the session's settings
    opt RAG enabled, in general and for the session
        S->>K: Retrieve(question, top k)
        K->>G: embed question
        G-->>K: embedding
        K->>K: leave out chunks below the minimum relevance score
        K-->>S: relevant chunks, if any
    end
    S->>S: name Session if still default
    S->>C: add user message
    C->>C: apply MemoryPolicy
    opt summary policy and more than 4 messages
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
