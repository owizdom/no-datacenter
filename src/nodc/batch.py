"""Batch: send multiple-choice questions through the room and score the answers.

Rows are JSON lines with question, choices (4 strings) and answer (A-D or 0-3),
the AfriMMLU layout. Writes answers.jsonl and run.json into --out.
"""
import argparse
import json
import os
import re
import time
import urllib.request

LETTERS = "ABCD"
# \w is Unicode-aware, so Twi and Ewe letters (e.g. U+025B, U+0254, U+0256) are not boundaries.
_LETTER = re.compile(r"(?<!\w)([ABCDabcd])(?!\w)")
# a lowercase "a" after "answer is" is the English article, so only b, c, d count in lowercase
_MARKED = re.compile(r"(?i:answer)\s*(?:(?i:is)\s*)?[:\-]?\s*\(?([ABCDbcd])(?!\w)")


def parse_letter(text):
    """The answer letter: an explicit 'answer: X' wins, else the first standalone A-D."""
    m = _MARKED.search(text or "")
    if m:
        return m.group(1).upper()
    for m in _LETTER.finditer(text or ""):
        c = m.group(1)
        # a lone lowercase "a" is usually the English article, not a choice
        if c == "a":
            continue
        return c.upper()
    return None


def load_rows(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f):
            if not line.strip():
                continue
            r = json.loads(line)
            ans = r["answer"]
            if isinstance(ans, int) and 0 <= ans < 4:
                ans = LETTERS[ans]
            elif isinstance(ans, str) and ans.strip().upper() in LETTERS and len(ans.strip()) == 1:
                ans = ans.strip().upper()
            else:
                raise ValueError("row %d: answer %r is not A-D or 0-3" % (i, r["answer"]))
            if len(r["choices"]) != 4:
                raise ValueError("row %d: needs 4 choices" % i)
            rows.append({"id": str(r.get("id", "row-%d" % i)), "question": r["question"],
                         "choices": list(r["choices"]), "answer": ans})
    return rows


def prompt_for(row):
    opts = "\n".join("%s. %s" % (LETTERS[i], c) for i, c in enumerate(row["choices"]))
    return [{"role": "system", "content": "Answer with one letter: A, B, C or D."},
            {"role": "user", "content": "%s\n\n%s\n\nAnswer:" % (row["question"], opts)}]


def accuracy(rows, letters):
    if not rows:
        return 0.0
    return sum(1 for r in rows if letters.get(r["id"]) == r["answer"]) / len(rows)


def _post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def run(relay_url, rows, max_tokens=8, timeout_s=3600, poll_s=1.0):
    base = relay_url.rstrip("/")
    t0 = time.time()
    bid = _post(base + "/batch", {"jobs": [{"id": r["id"], "messages": prompt_for(r),
                                            "max_tokens": max_tokens} for r in rows]})["batch_id"]
    while time.time() - t0 < timeout_s:
        with urllib.request.urlopen("%s/batch?id=%s" % (base, bid), timeout=30) as r:
            st = json.loads(r.read())
        if st["done"] == st["total"]:
            return st["results"], time.time() - t0
        time.sleep(poll_s)
    raise TimeoutError("batch %s unfinished after %ss" % (bid, timeout_s))


def main():
    ap = argparse.ArgumentParser(description="Run questions through the room.")
    ap.add_argument("--relay", required=True)
    ap.add_argument("--rows", required=True, help="JSONL with question, choices, answer")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-tokens", type=int, default=8)
    ap.add_argument("--out", default="run")
    a = ap.parse_args()
    rows = load_rows(a.rows)
    if a.limit:
        rows = rows[: a.limit]
    texts, seconds = run(a.relay, rows, a.max_tokens)
    letters = {k: parse_letter(v) for k, v in texts.items()}
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "answers.jsonl"), "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps({"id": r["id"], "letter": letters.get(r["id"]),
                                "text": texts.get(r["id"])}, ensure_ascii=False) + "\n")
    with open(os.path.join(a.out, "run.json"), "w", encoding="utf-8") as f:
        json.dump({"seconds": round(seconds, 3), "rows": len(rows),
                   "accuracy": accuracy(rows, letters)}, f)
    print("%d questions in %.1fs, accuracy %.1f%% (chance is 25%%)"
          % (len(rows), seconds, 100 * accuracy(rows, letters)))


if __name__ == "__main__":
    main()
