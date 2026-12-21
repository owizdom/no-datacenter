# Pilot: 45 minutes, 3 to 5 laptops, one Wi-Fi

A small run of the workshop before the real one. It tests Windows laptops, and its photos and numbers become the "previous workshops" evidence.

## Organiser (one laptop)

1. Join the same Wi-Fi as everyone. Find your address: on macOS `ipconfig getifaddr en0`, on Windows `ipconfig` (IPv4 Address).
2. Start the relay: `cd src && python3 -m nodc.relay --port 8080 --prices ../data/prices.json`
3. Open `http://<your address>:8080/` on a screen everyone can see.
4. Have the questions ready: `python3 src/nodc/afrimmlu.py data/afrimmlu/twi-test.tsv --lang twi --out data/twi.jsonl`

## Each attendee (10 minutes)

1. Install Python 3.9 or newer (python.org; on Windows tick "Add Python to PATH").
2. Install Ollama (ollama.com), then run `ollama pull gemma3:1b` (806 MB; pull it before the day if the Wi-Fi is slow).
3. Download this repository as a ZIP from GitHub and unzip it.
4. In the unzipped folder: `cd src` then `python -m nodc.node --relay http://<organiser address>:8080 --model gemma3:1b --name <your name>` (use `python3` on macOS).
5. Your laptop appears on the board with its measured speed.

## The run (30 minutes)

1. Baseline with one laptop serving: the others stop their node with Ctrl+C. Run `python3 src/nodc/batch.py --relay http://127.0.0.1:8080 --rows data/twi.jsonl --limit 100 --out runs/baseline`
2. Everyone starts their node again. Same command with `--out runs/room`.
3. `python3 src/nodc/verify.py runs/baseline runs/room` prints ACCEPTED and the speed-up, or REJECTED with the changed answers.
4. Take a photo of the room and the board, and a screenshot of the verifier line.

## Write down

- Each laptop's operating system, memory and measured tokens per second (the board shows the speed).
- Anything that failed to install, and on which system.
- Baseline seconds, room seconds, verifier result.
