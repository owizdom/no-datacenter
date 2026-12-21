# 0001: room network prototype

Status: drafted 2026-12-21, amended the same day after review round 1 (A3, A4, A6, verify wording) for the AMLD Africa 2027 workshop proposal ("No Datacenter Required"). Awaiting Wisdom's approval.

## Objective

Laptops in one room serve a small open model as one network. Each laptop dials out to a relay, takes jobs, answers them with its local model server, and reports tokens. A board shows the room's throughput and what the same tokens cost at a Darkbloom list price. A batch tool runs AfriMMLU (Twi, Ewe) questions through the room. A verifier scores race entries.

The first use is a 60 to 90 second demo video attached to the proposal. The same code becomes the workshop kit if the proposal is accepted.

## Non-goals

- No payments, accounts, attestation, encryption or trust between nodes. Attendees are in one room with one organiser.
- No connection to Darkbloom's network. Darkbloom appears only as a price for comparison and as a separate API attendees can call.
- No model training, no new model.
- No third-party Python packages. Attendees run it on Windows, macOS and Linux with only Python 3.9 or newer and a local model server (Ollama or llama.cpp's llama-server).

## Design

- `relay`: one HTTP server (stdlib). Nodes join, long-poll for jobs, post results. Jobs have a lease. A job whose lease expires goes back on the queue. A result for an expired or unknown lease is refused, so each job has exactly one accepted answer.
- `node`: joins the relay, loops on long-poll, calls the local OpenAI-compatible endpoint (`/v1/chat/completions`), posts the answer with completion tokens and seconds. Serving starts with one fixed-prompt measurement that is posted for the same node (`--no-bench` skips it); `--bench` alone measures and exits.
- `batch`: turns AfriMMLU rows (question, choices, answer) into prompts, submits them, waits, parses a letter A to D from each answer, writes `answers.jsonl`, prints accuracy and wall time.
- `verify`: compares an entry's `answers.jsonl` with the baseline. Any changed, missing or extra answer rejects the entry. Otherwise it reports the wall time against the baseline. It judges one entry at a time; the organiser keeps the record and makes the fastest accepted run the next baseline.
- `board`: one HTML page served by the relay, polling `/stats` every 2 s.

## Acceptance tests (tests/)

- A1: a node joins, takes a job from a submitted batch, posts a result, and the batch reports it done with that text.
- A2: a job leased to a node that goes silent is re-queued after the lease and finished by another node; the batch holds exactly one answer per job; the late result from the first node is refused.
- A3: `/stats` sums completion tokens per node (each node's own jobs) and in total; the cost line equals tokens times the configured price; `/` serves the board HTML.
- A4: a bench report appears in `/stats` for that node, and a laptop that measures and then serves shows as one node.
- A5: `verify` accepts an entry whose answers all match and reports its seconds; rejects an entry with one changed answer and names the job id.
- A6: letter parsing takes an explicit "answer: X" (or "answer is X") first, else the first standalone A, B, C or D; a lowercase "a" is never a choice; Twi and Ewe letters are not word boundaries; accuracy over AfriMMLU-format rows is correct; rows whose answer is not A to D or 0 to 3 are refused at load time.
- A7: no module under `src/` imports anything outside the Python standard library.
- A8 (manual, recorded in JOURNAL): two nodes on one Mac against Ollama `smollm2:135m` finish a 20-question batch and the board shows both.

Tripwire: `scripts/test.sh` fails if zero tests ran or any test was skipped.

## Pre-mortem

- Venue Wi-Fi isolates clients: nodes only dial out to the relay, so the relay can run on any reachable host, including a cheap cloud VM.
- Slow laptops hold leases too long: the lease is configurable and a late result is refused, not double-counted.
- A small model is near chance on Twi and Ewe (the IrokoBench paper reports these among the weakest languages): the race scores speed with identical answers, not accuracy.
- Data: AfriMMLU's Hugging Face card lists apache-2.0 (read 2026-12-21); the paper text says CC BY-SA 4.0. Rows are not committed until this is settled; tests use synthetic rows.
