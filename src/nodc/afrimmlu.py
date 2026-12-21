"""Convert an AfriMMLU TSV file (data/<lang>/test.tsv) into batch rows (JSONL).

Columns used: question, choices, answer, subject. `choices` may be a list
literal in text form; `answer` may be a letter or an index. Rows that cannot
be read are counted and skipped, never guessed.
"""
import argparse
import ast
import csv
import json
import sys

csv.field_size_limit(10_000_000)


def _choices(raw):
    raw = (raw or "").strip()
    try:
        val = json.loads(raw)
    except ValueError:
        try:
            val = ast.literal_eval(raw)
        except (ValueError, SyntaxError):
            return None
    if isinstance(val, (list, tuple)) and len(val) == 4 and all(isinstance(c, str) for c in val):
        return list(val)
    return None


def _answer(raw):
    raw = (raw or "").strip()
    if raw.upper() in ("A", "B", "C", "D"):
        return raw.upper()
    if raw.isdigit() and 0 <= int(raw) < 4:
        return "ABCD"[int(raw)]
    return None


def convert(tsv_path, lang, out):
    kept = skipped = 0
    with open(tsv_path, encoding="utf-8", newline="") as f:
        for i, r in enumerate(csv.DictReader(f, delimiter="\t")):
            ch, ans = _choices(r.get("choices")), _answer(r.get("answer"))
            q = (r.get("question") or "").strip()
            if not (ch and ans and q):
                skipped += 1
                continue
            out.write(json.dumps({"id": "%s-%03d" % (lang, i), "question": q, "choices": ch,
                                  "answer": ans, "subject": r.get("subject", "")},
                                 ensure_ascii=False) + "\n")
            kept += 1
    return kept, skipped


def main():
    ap = argparse.ArgumentParser(description="AfriMMLU TSV to batch JSONL")
    ap.add_argument("tsv")
    ap.add_argument("--lang", required=True, help="e.g. twi or ewe; used in row ids")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(a.out, "w", encoding="utf-8") as out:
        kept, skipped = convert(a.tsv, a.lang, out)
    print("%d rows written, %d skipped" % (kept, skipped), file=sys.stderr)


if __name__ == "__main__":
    main()
