"""Unit tests for the factory itself (no Docker, no network, no API key).
Run: python -m unittest discover -s factory_tests -v
"""

import builtins
import io
import json
import re
import runpy
import unittest
from pathlib import Path

from factory import pipeline

ROOT = Path(__file__).resolve().parent.parent
TASKS = sorted(p for p in (ROOT / "tasks").iterdir() if p.is_dir())
BASE = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


class FakeRepo:
    def __init__(self, files):
        self.files = files

    def show(self, rel):
        return self.files.get(rel)


OLD = 'def f(x):\n    return x\n'
NEW = ('def f(x):\n    """Return x.\n\n    Defaults to True and x == 1.\n    """\n'
       '    if x == 1 and True:\n        return x + 1\n    return x\n')


class Mutation(unittest.TestCase):
    def test_docstring_lines_are_never_mutated(self):
        found = pipeline.mutants(FakeRepo({"src/click/m.py": OLD}), {"src/click/m.py": NEW})
        lines = {int(re.search(r":(\d+):", d).group(1)) for d, _ in found}
        self.assertTrue(found)
        self.assertFalse(lines & {2, 3, 4, 5}, "a docstring line was mutated")

    def test_mutants_compile_and_change_one_line(self):
        for desc, files in pipeline.mutants(FakeRepo({"src/click/m.py": OLD}), {"src/click/m.py": NEW}):
            text = files["src/click/m.py"]
            compile(text, "m.py", "exec")
            diff = [a for a, b in zip(NEW.splitlines(), text.splitlines()) if a != b]
            self.assertEqual(len(diff), 1, desc)


class Edits(unittest.TestCase):
    def test_search_must_match_once(self):
        repo = FakeRepo({"src/click/m.py": "a = 1\na = 1\n"})
        with self.assertRaises(pipeline.EditError):
            pipeline.apply_edits(repo, [{"path": "src/click/m.py", "search": "a = 1", "replace": "a = 2"}])

    def test_edits_outside_src_are_rejected(self):
        with self.assertRaises(pipeline.EditError):
            pipeline.apply_edits(FakeRepo({}), [{"path": "tests/conftest.py", "search": "", "replace": "x"}])

    def test_patch_round_trip(self):
        repo = FakeRepo({"src/click/m.py": OLD})
        files = pipeline.apply_edits(repo, [{"path": "src/click/m.py", "search": "return x", "replace": "return 2 * x"}])
        patch = pipeline.make_patch(repo, files)
        self.assertIn("-    return x", patch)
        self.assertIn("+    return 2 * x", patch)


class Reward(unittest.TestCase):
    def grade(self, results, f2p, p2p):
        files = {"/logs/verifier/results.json": json.dumps(results), "/tests/fail_to_pass.json": json.dumps(f2p),
                 "/tests/pass_to_pass.json": json.dumps(p2p)}
        written, real_open = {}, builtins.open

        def fake_open(path, mode="r", *a, **k):
            if "w" in mode:
                buf = written[path] = io.StringIO()
                buf.close = lambda: None
                return buf
            return io.StringIO(files[path]) if path in files else real_open(path, mode, *a, **k)
        builtins.open = fake_open
        try:
            runpy.run_path(str(ROOT / "factory" / "templates" / "grade.py"))
        finally:
            builtins.open = real_open
        return float(written["/logs/verifier/reward.txt"].getvalue())

    def test_reward_rule(self):
        f2p, p2p = ["n1", "n2", "n3", "n4"], ["o1", "o2"]
        self.assertEqual(self.grade({"o1": "passed", "o2": "passed"}, f2p, p2p), 0.0)
        self.assertEqual(self.grade({**dict.fromkeys(f2p + p2p, "passed")}, f2p, p2p), 1.0)
        self.assertEqual(self.grade({"n1": "passed", "o1": "passed", "o2": "passed"}, f2p, p2p), 0.25)
        self.assertEqual(self.grade({**dict.fromkeys(f2p, "passed"), "o1": "passed"}, f2p, p2p), 0.0)


class Failures(unittest.TestCase):
    """The fair-failure rule: a regression only in a test file the agent edited is UNSTATED."""

    def test_classes(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("cf", ROOT / "scripts" / "classify_failures.py")
        cf = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cf)
        log = "REGRESSION tests/test_info_dict.py::test_context\nfail_to_pass 9/9  reward 0.0000\n"
        self.assertEqual(cf.classify(log, {"test_info_dict.py"})[0], "UNSTATED")
        self.assertEqual(cf.classify(log, set())[0], "REGRESSION")
        self.assertEqual(cf.classify("FAIL tests/test_feature_x.py::t\n" + log, {"test_info_dict.py"})[0],
                         "FEATURE-MISS")
        self.assertEqual(cf.classify("fail_to_pass 9/9  reward 1.0000", set())[0], "SOLVED")
        self.assertEqual(cf.classify("TAMPER: x\nreward 0.0000", set())[0], "HARNESS")


class Packages(unittest.TestCase):
    """Every committed task folder has the Harbor 0.25 layout and consistent metadata."""

    def test_at_least_five_tasks(self):
        self.assertGreaterEqual(len(TASKS), 5)

    def test_layout_and_metadata(self):
        for t in TASKS:
            with self.subTest(task=t.name):
                for rel in ["instruction.md", "task.toml", "environment/Dockerfile", "solution/solve.sh",
                            "solution/solution.patch", "tests/test.sh", "tests/grade.py", "tests/integrity.sh",
                            "tests/integrity.expected", "tests/fail_to_pass.json", "tests/pass_to_pass.json"]:
                    self.assertTrue((t / rel).is_file(), rel)
                toml = (t / "task.toml").read_text()
                self.assertIn(f'base_commit = "{BASE}"', toml)
                self.assertNotIn("{commit}", (t / "tests/test.sh").read_text())
                self.assertIn(BASE, (t / "environment/Dockerfile").read_text())
                self.assertRegex((t / "environment/Dockerfile").read_text(), r"FROM python:3\.12-slim@sha256:[0-9a-f]{64}")
                f2p = json.loads((t / "tests/fail_to_pass.json").read_text())
                self.assertGreaterEqual(len(f2p), pipeline.MIN_TESTS)
                self.assertTrue(all(n.startswith("tests/test_feature_") for n in f2p))
                self.assertGreater(len(json.loads((t / "tests/pass_to_pass.json").read_text())), 2000)
                self.assertTrue((t / "solution/solution.patch").read_text().startswith("--- a/src/click/"))
                expected = (t / "tests/integrity.expected").read_text()
                for arch in ("x86_64", "aarch64"):  # verifies on Intel/AMD and Apple Silicon
                    self.assertRegex(expected, rf"(?m)^toolchain-{arch} [0-9a-f]{{64}}$")
                self.assertIn('want "toolchain-$HOSTTYPE"', (t / "tests/test.sh").read_text())
                self.assertIn(pipeline.GRADER_NOTE, (t / "instruction.md").read_text())

    def test_tasks_are_distinct(self):
        insts = {t.name: (t / "instruction.md").read_text() for t in TASKS}
        self.assertEqual(len(set(insts.values())), len(insts))
        cats = {re.search(r'^category = "(.+)"', (t / "task.toml").read_text(), re.M).group(1) for t in TASKS}
        self.assertGreaterEqual(len(cats), 5)


if __name__ == "__main__":
    unittest.main()
