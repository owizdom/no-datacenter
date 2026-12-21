"""AfriMMLU TSV conversion (synthetic rows; real rows are not committed)."""
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from nodc import afrimmlu, batch  # noqa: E402

TSV = (
    "subject\tquestion\tchoices\tanswer\n"
    "geo\tD\u025bn ne Ghana ahenkuro?\t['Kumasi', 'Nkran', 'Tamale', 'Ho']\tB\n"
    "math\tS\u025b wode 2 ka 2 a?\t[\"3\", \"4\", \"5\", \"6\"]\t1\n"
    "bad\tno choices\t['only one']\tA\n"
    "bad\tbad answer\t['a', 'b', 'c', 'd']\tE\n"
)


class ConvertTests(unittest.TestCase):
    def test_converts_good_rows_and_skips_bad(self):
        with tempfile.TemporaryDirectory() as t:
            src = os.path.join(t, "test.tsv")
            with open(src, "w", encoding="utf-8") as f:
                f.write(TSV)
            out = io.StringIO()
            kept, skipped = afrimmlu.convert(src, "twi", out)
            self.assertEqual((kept, skipped), (2, 2))
            dst = os.path.join(t, "rows.jsonl")
            with open(dst, "w", encoding="utf-8") as f:
                f.write(out.getvalue())
            rows = batch.load_rows(dst)
            self.assertEqual([r["answer"] for r in rows], ["B", "B"])
            self.assertEqual(rows[0]["choices"][1], "Nkran")
            self.assertEqual(rows[0]["id"], "twi-000")


if __name__ == "__main__":
    unittest.main()
