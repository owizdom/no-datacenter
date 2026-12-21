"""Verifier for the race: an entry counts only if every answer matches the baseline.

The fastest accepted entry is the new record and becomes the next baseline.
"""
import argparse
import json
import os
import sys


def _answers(d):
    out = {}
    with open(os.path.join(d, "answers.jsonl"), encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                out[str(r["id"])] = r.get("letter")
    return out


def _seconds(d):
    with open(os.path.join(d, "run.json"), encoding="utf-8") as f:
        return float(json.load(f)["seconds"])


def verify(baseline_dir, entry_dir):
    base, entry = _answers(baseline_dir), _answers(entry_dir)
    missing = sorted(set(base) - set(entry))
    extra = sorted(set(entry) - set(base))
    changed = sorted(k for k in base if k in entry and entry[k] != base[k])
    detail = {"seconds": _seconds(entry_dir), "baseline_seconds": _seconds(baseline_dir),
              "missing": missing, "extra": extra, "changed": changed}
    return not (missing or extra or changed), detail


def main():
    ap = argparse.ArgumentParser(description="Score a race entry against the baseline.")
    ap.add_argument("baseline")
    ap.add_argument("entry")
    a = ap.parse_args()
    ok, d = verify(a.baseline, a.entry)
    if ok:
        print("ACCEPTED: %.1fs vs baseline %.1fs (%.2fx)"
              % (d["seconds"], d["baseline_seconds"], d["baseline_seconds"] / max(d["seconds"], 1e-9)))
        return 0
    print("REJECTED: changed %s, missing %s, extra %s"
          % (d["changed"][:10], d["missing"][:10], d["extra"][:10]))
    return 1


if __name__ == "__main__":
    sys.exit(main())
