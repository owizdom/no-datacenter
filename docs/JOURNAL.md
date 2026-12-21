# JOURNAL

## Snapshot (rewrite each wave)

- Purpose: prototype and future kit for the AMLD Africa 2027 workshop "No Datacenter Required" (Accra, 22 to 25 March 2027). Plan: /Users/macbook/.claude/plans/fecada4a-67ae-49c7-85e7-60eba27ec741-drafts/plan-for-review.md. Proposal draft: ~/Desktop/docs/amld-africa-2027/proposal.md.
- Branch `owizdom/prototype`, committed and pushed to owizdom/no-datacenter, made PUBLIC by Wisdom on 2026-12-21.
- Spec 0001 drafted, not yet approved by Wisdom.
- Suite: 17 tests, green 3 runs in a row on Python 3.9.6 and 3.11. Tripwire in scripts/test.sh.
- Review round 1 ran on Opus 5.5 (Fable 5.2 hit its usage limit, resets Dec 23 16:00 Kigali time); reviewer and verifier models were therefore not different this round.
- Review: round-2 re-review of the round-1 fixes was stopped on Wisdom's call (2026-12-21: skip review for now, focus on the PoC, tackle it later). OPEN: rerun a fresh review before the kit is used in a workshop.
- Next: PoC demo with a better small model and real Twi/Ewe rows, then the demo video; Wisdom edits the proposal and submits by 4 Jan.

## Evidence (append only)

- 2026-12-21: AfriMMLU card (huggingface.co/datasets/masakhane/afrimmlu) lists licence apache-2.0, configs include twi and ewe, test split 500 rows each. The IrokoBench paper says CC BY-SA 4.0. Rows not committed.
- 2026-12-21: data/prices.json read from https://api.darkbloom.dev/v1/pricing; gemma-4-26b $0.032878 in, $0.120553 out per 1M tokens.
- 2026-12-21: mutation check: removing the lease test in `Relay.result`, or disabling `_requeue_expired`, fails A2 each time. Restored code is green.
- 2026-12-21 A8 (manual): relay plus two nodes on one M1 Pro Mac against Ollama smollm2:135m. Bench 162.1 tok/s. Two 20-question batches split 20/20 between laptops; verify ACCEPTED (identical answers). Board screenshot docs/evidence/board-2026-12-21.jpg. smollm2:135m scored 0% on the English sample (it answers D or rambles), so the demo needs a better small model.
- 2026-12-21: live run found reruns of the same question ids refused with 400. Regression test `test_same_ids_in_two_batches_both_finish` written first (failed), then fixed by keying jobs as batch:id.
- 2026-12-21 review round 1 (Opus 5.5, model reported by the agent): 4 in-scope CONFIRMED. F1 parse rule differed from spec A6 and "answer is a bit" parsed as A; F2 ASCII-only boundaries misread Twi and Ewe text ("D\u025bn ... B" gave D); F3 `--bench` then serve showed one laptop as two nodes; F4 A3 did not check per-node tokens (mutation crediting all tokens to one node passed). Regression tests written first: three failed, the A3 assertion passed (the code was right, only the test was weak). Fixed: Unicode boundaries, lowercase "a" never a choice, serve benches first on its own node id. F5 (0-3 answers) and F6 (record keeping) resolved by spec wording, my call as architect. Out of scope, listed as follow-ups: malformed result numbers after state change, non-numeric wait, empty backend choices, backend timeout logged as relay error, duplicate ids in an entry, AfriMMLU choices field type unverified.
- 2026-12-21: round-2 re-review (Opus 5.5) started on the fixes, then stopped before it reported, on Wisdom's instruction to focus on the PoC. No round-2 result exists.
- 2026-12-21: AfriMMLU converter (src/nodc/afrimmlu.py) with a synthetic-TSV test; scripts/demo.sh runs relay, N laptops, baseline, entry and verify on one machine. Live with smollm2:135m: 1 laptop 3.0 s, 3 laptops 2.0 s on 20 questions, verify ACCEPTED (1.50x). Real Twi/Ewe rows (data/twi/test.tsv 143,888 bytes, data/ewe/test.tsv 150,185 bytes) and gemma3:1b (806 MB) await Wisdom's OK to download.
- 2026-12-21, with Wisdom's yes to both downloads: AfriMMLU data/twi/test.tsv and data/ewe/test.tsv (500 rows each, converted 500/500, not committed) and Ollama gemma3:1b (806 MB). Demo on 100 Twi rows (all elementary_mathematics): 1 node 31.2 s, 3 nodes 15.1 s, then 32.2 s vs 16.1 s, then 33.2 s vs 15.1 s (the video run), all ACCEPTED. Full sets through 3 nodes: Twi 500 in 72.4 s, 27.6%; Ewe 500 in 76.5 s, 28.8%; 0 unparsed. Key distribution A103 B129 C138 D130 in both, so always-C scores 27.6%: gemma3:1b equals the best constant guess on Twi. Video (49 s) built from headless-Chrome frames of the board only (no screen recording): docs/media/demo.mp4, board.gif.
- 2026-12-21 ~18:14: Wisdom submitted the AMLD Africa 2027 workshop form (solo, in person). The application links to this repo and to docs/media/demo.mp4 on branch owizdom/prototype, so that branch, path and video must stay in place while the application is open.
