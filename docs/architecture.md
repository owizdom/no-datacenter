# Architecture

Four small programs and one page, all standard-library Python.

```mermaid
flowchart TB
    subgraph room["The room"]
        direction TB
        L1["Laptop 1: node + local model (Ollama or llama-server)"]
        L2["Laptop 2: node + local model"]
        L3["Laptop N: node + local model"]
    end
    R["Relay (organiser machine or any reachable host)"]
    B["Board page /"]
    BT["batch.py: questions in, answers.jsonl out"]
    V["verify.py: entry vs baseline"]
    L1 -- "dial out: join, long-poll /next, post /result" --> R
    L2 --> R
    L3 --> R
    BT -- "POST /batch, poll /batch?id" --> R
    B -- "GET /stats every 2 s" --> R
    BT -- "runs/<team>/answers.jsonl + run.json" --> V
```

## Job life cycle

```mermaid
sequenceDiagram
    participant Batch as batch.py
    participant Relay
    participant Node as node (laptop)
    participant Model as local model
    Batch->>Relay: POST /batch (questions)
    Node->>Relay: GET /next (long-poll)
    Relay-->>Node: job + lease (expires after --lease seconds)
    Node->>Model: /v1/chat/completions, temperature 0
    Model-->>Node: answer + completion tokens
    Node->>Relay: POST /result (job, lease, answer, tokens, seconds)
    alt lease still current
        Relay-->>Node: 200, answer stored, tokens counted
    else lease expired or replaced
        Relay-->>Node: 409, answer dropped
    end
    Batch->>Relay: GET /batch?id (until done == total)
```

## Rules the relay keeps

- Nodes only make outbound requests. Venue Wi-Fi that blocks laptop-to-laptop traffic still works, and the relay can run on a cloud VM.
- A job has one lease at a time. When a lease expires, the job goes to the front of the queue. A late answer from the old lease is refused with 409, so every question ends with exactly one answer and tokens are never counted twice.
- Question ids only need to be unique inside one batch, so a race can rerun the same questions many times.
- A node that the relay does not know (for example after a relay restart) gets 404 and joins again on its own.

## HTTP endpoints

- `POST /join` `{name, hw}` returns `{node_id}`.
- `GET /next?node=ID&wait=S` returns a job `{job_id, qid, lease, messages, max_tokens}`, or 204 if none arrived within S seconds (at most 30).
- `POST /result` `{node, job_id, lease, text, completion_tokens, seconds}` returns 200, or 409 when the lease is no longer current.
- `POST /bench` `{node, tok_s}` stores a laptop's measured speed.
- `POST /batch` `{jobs: [{id, messages, max_tokens}]}` returns `{batch_id}`.
- `GET /batch?id=X` returns `{done, total, results: {question id: answer text}}`.
- `GET /stats` returns per-laptop tokens, jobs and speeds, room totals, and the cost line.
- `GET /` serves the board.

## The race

`verify.py baseline entry` accepts an entry only when its answers file has the same question ids and the same parsed letter for each one. Then the entry's wall time is compared with the baseline's. Answers are generated at temperature 0, so a change that keeps outputs identical (more laptops, better batching, a faster model server build, speculative decoding) can win. A change that alters any answer cannot.

## Cost line

The board multiplies output tokens by one model's output price from `data/prices.json`, read from Darkbloom's public pricing endpoint. It is a comparison of token counts at a list price, not a quality comparison: the room's small model and the listed model differ.
