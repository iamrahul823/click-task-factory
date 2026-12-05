"""Prompt builders. Pure functions of their inputs, so replay runs are deterministic."""

import json

# Variation matrix: one task per category, so tasks differ in behaviour, not wording.
CATEGORIES = {
    "A": ("param-type", "a new click.ParamType subclass that parses and converts a value with clear rules"),
    "B": ("command-structure", "new Group/Command behaviour for how commands are found, named, listed or invoked"),
    "C": ("param-interaction", "a rule that links two or more parameters of one command, checked at parse time"),
    "D": ("help-output", "a change to what --help or usage text shows, and how it is formatted"),
    "E": ("runtime-utility", "new behaviour in click.testing.CliRunner, click.Context, or environment-variable handling"),
}


def propose(api_map):
    cats = "\n".join(f"{k} ({v[0]}): {v[1]}" for k, v in CATEGORIES.items())
    return f"""You design feature-development tasks that evaluate AI coding agents on the Python
library pallets/click (release 8.5.1).

Public API of src/click at the base commit:
{api_map}

Propose exactly 2 candidate features for EACH category (10 total):
{cats}

Rules for every candidate:
- New behaviour or a change to existing behaviour. Never a bug fix.
- Must not exist in click 8.5.1 or in any later click release.
- Realistic: something click users plausibly request in an issue.
- Size: about 30-150 changed lines in src/click; a senior engineer needs 1-3 hours.
- Testable through the public API with pytest and click.testing.CliRunner. Deterministic.
  No network, no real terminal, no sleeps, no platform-specific behaviour.
- Backward compatible: behaviour is unchanged when the new feature is not used.
- No new third-party dependencies.
- The two candidates of one category must differ in behaviour. No two candidates may
  introduce the same new identifier.

Return JSON:
{{"proposals": [{{"id": "kebab-case slug, max 4 words", "category": "A|B|C|D|E",
"title": "one line", "summary": "2-4 sentences: what users can do and the key rules",
"new_identifiers": ["every NEW public class, function, method or parameter name"],
"files": ["src/click/<module>.py files that must change"]}}]}}"""


def implement(prop, source, context, prev=None, feedback=None):
    files = "\n\n".join(f"=== {p} ===\n{t}" for p, t in source.items() if t is not None)
    fix = "" if not feedback else f"""

YOUR PREVIOUS ANSWER:
{json.dumps(prev)}

IT FAILED AUTOMATED VALIDATION. Problems:
{feedback}

Fix every problem. Return the complete corrected JSON (all keys), not a diff of your answer."""
    return f"""You are a senior maintainer of pallets/click. Implement this feature on click 8.5.1
and write a task package that evaluates an AI coding agent on the same feature.

FEATURE:
{json.dumps({k: prop[k] for k in ("title", "summary", "new_identifiers", "files")}, indent=1)}

CURRENT SOURCE (you may edit these files, and add new modules under src/click/ if needed):
{files}

tests/test_imports.py (`import click` may only load the allowed stdlib modules; import
anything else lazily inside functions):
{context["test_imports"]}

Test style of this project (tests/test_options.py, start):
{context["style"]}

Return JSON with exactly these keys:
"instruction": Markdown task statement for an AI coding agent working in the repository root.
  Write it like a precise feature request: a short motivation; the exact public API (names,
  signatures, defaults, where it is importable from); every behaviour rule; the exact text of
  every error message the tests check; 2-3 short usage examples with expected output.
  EVERY behaviour the tests check MUST be stated. Do not mention tests, test files or a
  reference solution. Do not prescribe private internals.
"edits": list of {{"path", "search", "replace"}}. "search" is a verbatim copy of contiguous
  lines of the CURRENT file and must occur exactly once in it; "replace" is the new text.
  Use an empty "search" only to create a new file. Edit only src/click/*.py. Keep edits
  minimal and in click's style (type hints, docstrings).
"test_file": a complete pytest module that tests the feature ONLY through the public API
  (import click; from click.testing import CliRunner). 6-10 plain test functions (no classes),
  one behaviour rule each; cover normal use, edge cases and error cases. Every test must FAIL
  on unmodified click 8.5.1 and PASS with your edits. Tests must not emit warnings (pytest
  runs with -W error). No network, sleeps or real terminals. Tests must accept any correct
  implementation: assert observable behaviour, not private details.
Constraints: the existing test suite must still pass; do not edit existing tests.{fix}"""


def review(impl):
    return f"""You audit a coding task. An AI agent sees ONLY instruction.md; hidden tests grade it.
A task is unfair if a test checks a behaviour, name, signature, default or exact message that
instruction.md does not state or clearly imply.

instruction.md:
{impl["instruction"]}

hidden tests:
{impl["test_file"]}

Return JSON {{"unstated": ["one entry per tested behaviour that instruction.md does not state;
quote the test name and what is missing"]}}. Return an empty list if the task is fair.
Do not report style issues."""
