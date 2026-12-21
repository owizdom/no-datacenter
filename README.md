# No Datacenter Required

The laptops in a room serve an open model as one network. Each laptop dials out to a relay, answers questions with its own local model, and shows up on a shared board. A verifier scores a race to make the room faster without changing any answer.

![The board during a run](docs/media/board.gif)

One-minute video: [docs/media/demo.mp4](docs/media/demo.mp4)

## What a run shows (2026-12-21, one M1 Pro Mac, gemma3:1b in Ollama)

- 100 Twi questions from AfriMMLU: 33.2 s with one node, 15.1 s with three nodes, every answer identical, verifier ACCEPTED (2.2x). The three nodes were three processes on one Mac.
- All 500 Twi test questions: 27.6% correct, exactly what always answering C scores on this key. All 500 Ewe questions: 28.8%. Small open models still fail Ghanaian languages, and the room sees it live.

Built for a hands-on workshop proposed to AMLD Africa 2027 (Accra, 22 to 25 March 2027). Needs Python 3.9 or newer and a local model server, nothing else: no GPU, no internet once the model is on the laptop.

## Run it

On the organiser's machine:

    cd src && python3 -m nodc.relay --port 8080 --prices ../data/prices.json

Open `http://<organiser ip>:8080/` for the board.

On each laptop, with Ollama running and a model pulled (for example `ollama pull smollm2:135m`):

    cd src && python3 -m nodc.node --relay http://<organiser ip>:8080

The node measures its speed once, posts it to the board, then serves. `--bench` alone measures and exits; `--no-bench` serves without measuring.

llama.cpp works too: start `llama-server -m model.gguf --port 8081` and pass `--backend http://127.0.0.1:8081`.

Send questions through the room, then score a race entry:

    python3 src/nodc/batch.py --relay http://<organiser ip>:8080 --rows data/sample-en.jsonl --out runs/baseline
    python3 src/nodc/batch.py --relay http://<organiser ip>:8080 --rows data/sample-en.jsonl --out runs/team-a
    python3 src/nodc/verify.py runs/baseline runs/team-a

## One-machine demo

    scripts/demo.sh data/sample-en.jsonl smollm2:135m 1 3

Starts a relay and simulated laptops on this machine, runs a baseline with one laptop, then a race entry with three, and checks the entry with the verifier. The board is at http://127.0.0.1:8765/.

AfriMMLU rows convert with `python3 src/nodc/afrimmlu.py test.tsv --lang twi --out data/twi.jsonl`.

## What it refuses

- A result for an expired lease. The job has gone back to the queue, so each question ends with exactly one answer.
- A race entry with any missing, extra or changed answer.
- Question rows whose answer is not A to D or 0 to 3.

## Tests

    ./scripts/test.sh

The script fails if no tests ran or any test was skipped.

Prices in `data/prices.json` come from Darkbloom's public pricing endpoint, read on 2026-12-21.
