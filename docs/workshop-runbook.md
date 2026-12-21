# Workshop runbook

Session plan for "No Datacenter Required", about 3 hours, AMLD Africa 2027 (Accra, 22 to 25 March 2027). The proposal is not yet accepted. This runbook is what the kit has to support.

## Before the day

- Send attendees an install note one week ahead: Python 3.9 or newer, and Ollama or llama.cpp.
- USB kit for anyone offline: Ollama and llama.cpp installers for Windows, macOS and Linux, one small open model file, this repository, and the question files.
- Organiser brings a travel router and one spare laptop. The relay runs on the organiser's laptop, or on a cloud VM if venue Wi-Fi isolates clients.
- Question set: AfriMMLU Twi and Ewe test splits (500 rows each). Settle the licence first: the Hugging Face card says apache-2.0, the paper says CC BY-SA 4.0.

## In the room

- 0:00 to 0:20, the argument. Africa rents most of its AI compute. Idle machines can serve as infrastructure. Darkbloom (open compute) and Yukon (open research with verifiers) show both ideas working today.
- 0:20 to 0:50, "What can your laptop serve?" Everyone runs `python3 -m nodc.node --relay URL`. Each laptop measures itself, its speed appears on the board, and the board adds them up for the whole room. The same process keeps running and serves in the next part.
- 0:50 to 1:40, "The room is the datacenter." Nodes are already running. The organiser runs `batch.py` on the Twi and Ewe questions. The board shows each laptop's share and the cost of the same tokens at a Darkbloom list price.
- 1:40 to 2:40, "Accra.fast." The organiser's run is the baseline. Teams try to make the room faster without changing any answer. Each team's run goes through `verify.py`, and the fastest accepted run becomes the new baseline.
- 2:40 to 3:00, discussion: what an hour of a laptop is worth, who would pay, keeping data in the country, running this on a university lab overnight.

## Fallbacks

- A laptop is too weak or will not install: the attendee pairs with a neighbour.
- No internet: the relay runs on the organiser's laptop over the travel router, and models come from the USB kit.
- The relay machine fails: start the relay on the spare laptop and point nodes at the new address. Nodes join again by themselves, and unfinished jobs need a new batch.
- The model is near chance on Twi and Ewe: the race ranks speed with identical answers, so accuracy does not decide it.

## After the day

- Publish the room's hardware table, the winning setup and the race log in the public repository.
