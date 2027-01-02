# Configure ChatterPy

ChatterPy and Datawaeve CLI use the following [configuration file](https://github.com/sasadangelo/chatterpy/blob/main/config.yaml), in the project root. To use another file, set the `CHATTERPY_CONFIG` environment variable to its path. Below is a description of the fields:

## Configure ChatterPy

### Provider and Model Configuration

These parameters configure the LLM provider (e.g., Ollama, LLamaCPP, WatsonX, OpenAI) and the model to use. The model name depends on the provider.

```
protocol:
  name: "ollama"
  api_url: http://localhost:11434
  model:
    name: "llama3.1:latest"
    parameters:
      ...
```

This is the default model: a new session starts with it, with the parameters set here, and keeps both. If you change
`protocol` later, the sessions that already have their settings stay on the earlier model, so add it to `models` (below),
or choose another model in each of them.

### More Models

`models` is optional. It lists other models a session can choose, so that two sessions can use two different ones in the
same run. Each entry is written like `protocol`, with its own provider, URL, parameters and context size:

```
models:
  - name: "ollama"
    api_url: http://localhost:11434
    model:
      name: "qwen2.5:0.5b"
      parameters:
        temperature: 0.2
        context_size: 8192
  - name: "openai"
    api_url: "https://api.openai.com/v1"
    model:
      name: "gpt-4"
```

- The model of `protocol` is always available and need not be listed; if it is, the values of `protocol` are used.
- A session remembers its model by provider and name, so the same pair cannot be listed twice.
- A session copies the [decoding parameters](#decoding-parameters) of its model when it starts to use it, and can then
  change them. The URL and any other parameter are read from this file at every start.
- If the model of a session is no longer here, a question in that session gets a message that asks to choose another one.

### Settings of a Session

Each session has its own model, decoding parameters, system message and RAG switch. A new session copies the defaults of
this file and keeps them; sessions created before version 0.6.0 follow the file until you set one of their settings, even
to the value it already has, and then keep them all. In the CLI:

| Command                 | What it does                                                                                                    |
| ----------------------- | --------------------------------------------------------------------------------------------------------------- |
| `/settings`             | Shows the settings of the current session                                                                       |
| `/model`                | Lists the models and asks for one; the session takes all the decoding parameters set for that model in the file |
| `/<parameter> <number>` | Changes one [decoding parameter](#decoding-parameters), for example `/temperature 0.2` or `/max_tokens 800`     |
| `/system <text>`        | Changes the system message                                                                                      |
| `/rag on` `/rag off`    | Uses the documents of the session in the answers, or not                                                        |

`/model 2` chooses the second model of the list without showing it. A change applies from the next question, and only to
that session. To go back to the parameters of the file, choose the same model again with `/model`.

The GUI has the same settings in its sidebar, under "Settings": the menu of the models, the temperature, the switch of the
documents, the system message and, under "More parameters", the other decoding parameters. "Parameters of config.yaml" goes
back to the parameters of the file. The CLI and the GUI change the same sessions, so a change made in one is seen in the
other.

### Decoding Parameters

Configure the decoding parameters of the model. A session copies them and can change each one with the command of the same
name, or in the GUI:

```
protocol:
  ...
    parameters:
      temperature: 0.9
      max_tokens: 500
      top_k: 40
      top_p: 0.9
      repeat_penalty: 1.1
      context_size: 8192
```

| Parameter        | What it does                                            | Values                                                     | Ollama           | OpenAI                  | WatsonX              |
| ---------------- | ------------------------------------------------------- | ---------------------------------------------------------- | ---------------- | ----------------------- | -------------------- |
| `temperature`    | How much the answers vary                               | 0 to 2                                                     | `temperature`    | `temperature`           | `temperature`        |
| `max_tokens`     | The longest answer, in tokens                           | 1 or more, or -1 for no limit where the provider allows it | `num_predict`    | `max_completion_tokens` | `max_tokens`         |
| `top_k`          | How many of the most likely tokens are considered       | 0 or more                                                  | `top_k`          | not used                | not used             |
| `top_p`          | Considers the most likely tokens up to this probability | 0 to 1                                                     | `top_p`          | `top_p`                 | `top_p`              |
| `repeat_penalty` | How much repetitions are discouraged                    | 0 to 2                                                     | `repeat_penalty` | `frequency_penalty`     | `repetition_penalty` |
| `context_size`   | How much text the model reads at once, in tokens        | 1 or more                                                  | `num_ctx`        | not used                | not used             |

- A parameter left out has the provider's default.
- A value out of range is an error: for the model of `protocol` ChatterPy does not start, for one of `models` the message
  appears when a session chooses it.
- "Not used" means that the provider's chat API has no such parameter: it is not sent, and `/settings` and the GUI say so.
- The same number does not mean the same in every provider: no penalty is 1 for `repeat_penalty` in Ollama, but 0 for the
  `frequency_penalty` of OpenAI.
- Parameters with other names, such as `seed`, are passed to the provider as they are, and cannot be changed in a session.

### Logging

Configure the logging:

```
log:
  level: "INFO"
  console: false
  file: "logs/chat.log"
  rotation: "10 MB"
  retention: "7 days"
  compression: "zip"
```

### System Message

Configure the system message a new session starts with:

```
system_message: |
  You are a helpful, respectful and honest assistant. Always answer as helpfully as possible, while being safe.
  Please ensure that your responses are socially unbiased and positive in nature.
  If a question does not make any sense, or is not factually coherent, explain why instead of answering something not correct.
  If you don't know the answer to a question, please don't share false information and say you don't know the answer.
```

### Memory Strategy

Choose the memory strategy: buffer, window, or summary. The `buffer` option allows the prompt to grow indefinitely, which can be problematic in the long term. The `window` strategy keeps only the last N messages in chat history, while the `summary` strategy creates a summary of the chat history.

```
memory:
  # possible values: buffer, window or summary
  chat_history: buffer
  # chat_history: buffer
  # chat_history: window
  # chat_history_window: 3 # only window
```

### Datawaeve Logging

Configure the Datawaeve logging:

```
datawave_log:
  level: "DEBUG"
  console: false
  file: "logs/datawave.log"
  rotation: "10 MB"
  retention: "7 days"
  compression: "zip"
```

## RAG Parameters

These parameters configure the Retrieval-Augmented Generation (RAG) component, which is enabled by default: set `enabled: false` to chat without retrieval in every session, whatever the settings of each one. With `enabled: true`, `/rag off` in the CLI, or the switch in the GUI, turns it off for one session: its documents stay, and more can be added, but its answers do not use them. ChatterPy currently supports Ollama embedding models (by default `embeddinggemma-2:570m`, 768 dimensions) and Qdrant in local mode as the vector store:

````
rag:
  enabled: true
  top_k_chunks: 10
  # Chunks with a lower similarity score are not given to the model; remove the line to keep every chunk
  min_relevance_score: 0.68
  document_chunk_size: 100
  document_chunk_overlap: 0
  qdrant_path: ~/.qdrant
  qdrant_collection: mycollection
  embedding_protocol: "ollama"
  # URL of the embedding provider, independent of protocol.api_url (the chat provider)
  embedding_api_url: http://localhost:11434
  # An embedding model (ollama pull embeddinggemma-2:570m); chat models such as llama3.1 cannot embed
  embedding_model: "embeddinggemma-2:570m"
  # Must match the embedding model; changing model means re-ingesting the documents
  embedding_vector_size: 768
  # embedding_distance_function allowed values: Cosine, Euclid, Dot
  embedding_distance_function: Cosine```
````

### Minimum relevance score

For each question, retrieval finds the `top_k_chunks` chunks closest to it, then keeps only those whose similarity score
is at or above `min_relevance_score`. When none is left, as for a greeting, the model answers without any excerpt. If
the setting is missing (as in a `config.yaml` written for an earlier version), every chunk found is kept.

With `Cosine`, the score is the cosine similarity between the question and the chunk (1 means the same direction); with
`Dot` it is the dot product, and with `Euclid` it is 1 / (1 + distance), so a higher score always means a closer chunk.
Its usual values depend on the embedding model. **0.68 is for the default model, `embeddinggemma-2:570m`, with
`Cosine`.** This model gives fairly high scores even to texts that have nothing in common, so a value that looks
reasonable, such as 0.5, would filter nothing. It was chosen by measuring the best score of 25 questions about three
documents (the PDF in `pdfs/` and two Wikipedia pages, one in Italian) and of 22 greetings and unrelated questions asked
of each document, in English and Italian, with chunks of 100 tokens:

| `min_relevance_score` | Questions about the documents that get excerpts | Unrelated questions that get excerpts |
| --------------------- | ----------------------------------------------- | ------------------------------------- |
| not set, or 0.55      | 25 of 25                                        | 66 of 66                              |
| 0.60                  | 25 of 25                                        | 49 of 66                              |
| 0.65                  | 23 of 25                                        | 17 of 66                              |
| **0.68**              | **23 of 25**                                    | **7 of 66**                           |
| 0.70                  | 23 of 25                                        | 5 of 66                               |
| 0.72                  | 20 of 25                                        | 3 of 66                               |

At 0.65 two questions about the documents already lose their excerpts. 0.68 keeps the same 23 and lets through far
fewer unrelated questions (7 of 66 instead of 17); above 0.70 more questions about the documents lose theirs (20 of 25
at 0.72). The value stays below that point because missing excerpts do more harm than a few useless ones. The two
groups overlap, so no value is perfect:

- a few very short messages still get excerpts in some documents ("ciao" and "ok" reach 0.74 in the Italian page);
- a request that does not name anything in the document, such as "Summarise the document" (0.61), gets none. Name the
  subject instead ("Who was Xenobi Amilen?"), or lower the value.

To choose a value for another embedding model or for your documents, ask a few greetings and a few real questions and
read the scores in the chat log (`logs/chat.log`, level INFO), then pick a value between the two groups:

```
Retrieval for <session ID>: kept 0 of 5 chunks (best score: 0.592, minimum: 0.68)
Retrieval for <session ID>: kept 4 of 5 chunks (best score: 0.806, minimum: 0.68)
```

## Database

Sessions, their messages, knowledge spaces and the list of each session's documents are kept in a database, so they
survive a restart. By default it is a SQLite file in your home folder; the chat, the GUI and DataWaeve create it, and
upgrade its schema, when they start:

```
database:
  url: sqlite:///~/.chatterpy/chatterpy.db
  echo: false # true logs every SQL statement
```

A relative SQLite path is relative to the project root. The document chunks are not in this file: they are in the
vector store (`rag.qdrant_path`). To start from scratch, stop ChatterPy and delete both.

### Provider-Specific Parameters

WatsonX requires the following additional parameters:

```
api_url: "https://<region>.ml.cloud.ibm.com"
parameters:
  decoding_method: sample
```

Ollama requires these additional parameters:

```
base_url: http://localhost:11434
```

Open AI requires these additional parameters:

```
base_url: "http://localhost:8000/v1"
```

## Set UP the Environment Variables

WatsonX and ChatGPT providers requires the setting of the following environment variables. In both the cases copy the `.env_sample` file to `.env` in the project root.

### WatsonX Environment Variables

You need to set the following environment variables:

```
WATSONX_APIKEY="<your WatsonX API Key>"
WATSONX_PROJECT_ID="<your WatsonX Project ID Here>"
```

### ChatGPT Environment Variables

You need to set the following environment variable:

```
OPENAI_API_KEY="<your OpenAI API Key>"
```
