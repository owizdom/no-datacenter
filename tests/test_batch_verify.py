"""A5 to A7: verifier, letter parsing, row loading, stdlib-only imports."""
import ast
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from nodc import batch, verify  # noqa: E402


def write_entry(d, answers, seconds):
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "answers.jsonl"), "w") as f:
        for jid, letter in answers:
            f.write(json.dumps({"id": jid, "letter": letter}) + "\n")
    with open(os.path.join(d, "run.json"), "w") as f:
        json.dump({"seconds": seconds}, f)


class VerifyTests(unittest.TestCase):
    def test_a5_accepts_identical_and_rejects_changed(self):
        with tempfile.TemporaryDirectory() as t:
            base, good, bad = (os.path.join(t, x) for x in ("base", "good", "bad"))
            answers = [("q1", "A"), ("q2", "C"), ("q3", None)]
            write_entry(base, answers, 30.0)
            write_entry(good, list(reversed(answers)), 12.5)
            write_entry(bad, [("q1", "A"), ("q2", "D"), ("q3", None)], 5.0)
            ok, detail = verify.verify(base, good)
            self.assertTrue(ok)
            self.assertEqual(detail["seconds"], 12.5)
            ok, detail = verify.verify(base, bad)
            self.assertFalse(ok)
            self.assertIn("q2", detail["changed"])

    def test_missing_answer_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            base, short = os.path.join(t, "base"), os.path.join(t, "short")
            write_entry(base, [("q1", "A"), ("q2", "B")], 10.0)
            write_entry(short, [("q1", "A")], 1.0)
            ok, detail = verify.verify(base, short)
            self.assertFalse(ok)
            self.assertIn("q2", detail["missing"])


class BatchTests(unittest.TestCase):
    def test_a6_parse_letter(self):
        self.assertEqual(batch.parse_letter("The answer is B."), "B")
        self.assertEqual(batch.parse_letter("C) because"), "C")
        self.assertEqual(batch.parse_letter("Answer: d"), "D")
        self.assertIsNone(batch.parse_letter("I am not sure"))
        self.assertEqual(batch.parse_letter("A cat. Answer: C"), "C")  # explicit answer wins (spec A6)
        self.assertEqual(batch.parse_letter("The answer is a bit unclear; C"), "C")

    def test_a6_parse_letter_twi_and_ewe_text(self):
        # regression: non-ASCII letters must not count as word boundaries
        self.assertEqual(batch.parse_letter("D\u025bn na \u025by\u025b nokware? B"), "B")
        self.assertEqual(batch.parse_letter("A\u0256e nye nyuie. C"), "C")
        self.assertEqual(batch.parse_letter("B\u0254 mm\u0254den. C"), "C")

    def test_a6_accuracy_and_loading(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "rows.jsonl")
            with open(p, "w") as f:
                f.write(json.dumps({"id": "q1", "question": "x?", "choices": ["a", "b", "c", "d"], "answer": "B"}) + "\n")
                f.write(json.dumps({"question": "y?", "choices": ["a", "b", "c", "d"], "answer": 2}) + "\n")
            rows = batch.load_rows(p)
            self.assertEqual([r["answer"] for r in rows], ["B", "C"])
            self.assertEqual(rows[1]["id"], "row-1")
            msgs = batch.prompt_for(rows[0])
            self.assertIn("A. a", msgs[-1]["content"])
            self.assertEqual(batch.accuracy(rows, {"q1": "B", "row-1": "A"}), 0.5)

    def test_a6_bad_answer_refused(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "rows.jsonl")
            with open(p, "w") as f:
                f.write(json.dumps({"question": "x?", "choices": ["a", "b", "c", "d"], "answer": "E"}) + "\n")
            with self.assertRaises(ValueError):
                batch.load_rows(p)


class StdlibOnlyTest(unittest.TestCase):
    def test_a7_no_third_party_imports(self):
        allowed = set(getattr(sys, "stdlib_module_names", ())) | {"nodc"}
        if len(allowed) == 1:  # Python 3.9: judge by where the module lives
            import importlib.util
            import sysconfig
            stdlib = os.path.realpath(sysconfig.get_paths()["stdlib"])

            class _Std(set):
                def __contains__(self, m):
                    if m == "nodc" or m in sys.builtin_module_names:
                        return True
                    spec = importlib.util.find_spec(m)
                    origin = os.path.realpath(spec.origin) if spec and spec.origin else ""
                    return origin.startswith(stdlib) and "site-packages" not in origin
            allowed = _Std()
        src = os.path.join(ROOT, "src")
        files = 0
        for dirpath, _, names in os.walk(src):
            for n in names:
                if not n.endswith(".py"):
                    continue
                files += 1
                tree = ast.parse(open(os.path.join(dirpath, n)).read())
                for node in ast.walk(tree):
                    mods = []
                    if isinstance(node, ast.Import):
                        mods = [a.name for a in node.names]
                    elif isinstance(node, ast.ImportFrom) and node.level == 0:
                        mods = [node.module]
                    for m in mods:
                        self.assertIn(m.split(".")[0], allowed, "%s imports %s" % (n, m))
        self.assertGreater(files, 0)


if __name__ == "__main__":
    unittest.main()


class WindowsEncodingTest(unittest.TestCase):
    def test_text_files_opened_with_utf8(self):
        # regression: Windows defaults to a legacy code page that cannot write Twi or Ewe letters
        src = os.path.join(ROOT, "src")
        bad = []
        for dirpath, _, names in os.walk(src):
            for n in names:
                if not n.endswith(".py"):
                    continue
                tree = ast.parse(open(os.path.join(dirpath, n), encoding="utf-8").read())
                for node in ast.walk(tree):
                    if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "open":
                        mode = node.args[1].value if len(node.args) > 1 and isinstance(node.args[1], ast.Constant) else "r"
                        if "b" in mode:
                            continue
                        if not any(k.arg == "encoding" for k in node.keywords):
                            bad.append("%s:%d" % (n, node.lineno))
        self.assertEqual(bad, [])
