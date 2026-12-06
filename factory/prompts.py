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


def propose(api_map, n_per_cat=2):
    cats = "\n".join(f"{k} ({v[0]}): {v[1]}" for k, v in CATEGORIES.items())
    return f"""You design feature-development tasks that evaluate AI coding agents on the Python
library pallets/click (release 8.5.1).

Public API of src/click at the base commit:
{api_map}

Propose exactly {n_per_cat} candidate features for EACH category ({n_per_cat * 5} total):
{cats}

Rules for every candidate:
- New behaviour or a change to existing behaviour. Never a bug fix.
- Must not exist in click 8.5.1 or in any later click release.
- Realistic: something click users plausibly request in an issue.
- Prefer features that are genuinely HARD for an AI agent: non-trivial logic, several
  interacting rules, edge cases, or coordination across more than one place in the code.
  Avoid thin wrappers and one-line conveniences.
- Size: about 40-200 changed lines in src/click; a senior engineer needs 1-4 hours.
- Testable through the public API with pytest and click.testing.CliRunner. Deterministic.
  No network, no real terminal, no sleeps, no platform-specific behaviour.
- Backward compatible: behaviour is unchanged when the new feature is not used.
- No new third-party dependencies.
- The candidates of one category must differ in behaviour. No two candidates may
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
  Write it as a REQUIREMENTS document (a feature request), NOT an implementation guide. State:
  a short motivation; the user-facing capability and the PUBLIC way it is used (the public
  name(s) the user imports or calls and the public call shape - e.g. how it appears as a
  decorator, as an option/argument type, or as a method/attribute a user invokes); the
  behaviour as acceptance criteria ("given ... when ... then ..."); and 2-3 short input->output
  usage examples.
  State ONLY what a user observes. Do NOT prescribe HOW to implement it: no private/internal
  method or attribute names or signatures, no "call <existing method>", no import-ordering or
  lazy-import mechanics, no exact __repr__ or internal object formatting, no step-by-step edits,
  no mention of which source file or line to change. A message counts as a requirement only if
  a user actually sees it (e.g. CLI error output on stderr); if so, describe that output, but do
  not dictate the exact wording of internal exceptions. Do not mention tests, test files or a
  reference solution.
"edits": list of {{"path", "search", "replace"}}. "search" is a verbatim copy of contiguous
  lines of the CURRENT file and must occur exactly once in it; "replace" is the new text.
  Use an empty "search" only to create a new file. Edit only src/click/*.py. Keep edits
  minimal and in click's style (type hints, docstrings).
"test_file": a complete pytest module that tests the feature ONLY through the public API
  (import click; from click.testing import CliRunner). 6-10 plain test functions (no classes),
  one behaviour rule each; cover normal use, edge cases and error cases. Every test must FAIL
  on unmodified click 8.5.1 and PASS with your edits. Assert the OBSERVABLE CONTRACT that the
  instruction states: returned or printed values, exit codes, and that an error occurs for
  invalid input. Prefer asserting the error TYPE (e.g. pytest.raises(click.BadParameter)) or a
  non-zero exit code over exact message strings; do NOT assert exact internal __repr__, private
  attribute names, or any wording or detail the instruction does not state as user-facing.
  Tests must not emit warnings (pytest runs with -W error). No network, sleeps or real terminals.
Constraints: the existing test suite must still pass; do not edit existing tests.{fix}"""


def review(impl):
    return f"""You audit a coding task for an AI coding agent. The agent sees ONLY instruction.md
and must design the implementation itself; hidden tests grade it. Judge two things.

1. FAIRNESS (hidden rules): a test is unfair if it asserts a behaviour, public name, call
   shape, default or user-facing result that is NOT derivable from instruction.md.
2. OVER-SPECIFICATION (gives away the implementation): instruction.md must say WHAT the user
   observes, not HOW to build it. Flag anything that dictates implementation - private or
   internal method/attribute names or signatures, "call <some method>", import-ordering or
   lazy-import mechanics, exact __repr__ or internal formatting, which source file or line to
   edit, or step-by-step build instructions.

instruction.md:
{impl["instruction"]}

hidden tests:
{impl["test_file"]}

Return JSON {{"hidden": ["one entry per tested behaviour not derivable from instruction.md;
quote the test name and what is missing"], "over_specified": ["one entry per implementation
detail instruction.md dictates that it should not; quote the phrase"]}}. Return empty lists if
the task is fair AND stated at the right level. Do not report style issues."""


def distractors(instruction, reference_edits, n=4):
    """Ask for plausible-but-wrong implementations; strong tests must reject all of them."""
    return f"""You are stress-testing the hidden test suite of a coding task by writing WRONG
implementations that a careless engineer might plausibly submit. A strong test suite must fail
on every one of them.

REQUIREMENTS (instruction.md the author wrote):
{instruction}

CORRECT REFERENCE IMPLEMENTATION (search/replace edits on pallets/click 8.5.1):
{json.dumps(reference_edits, indent=1)}

Produce {n} DISTINCT INCORRECT implementations. Each must:
- look like a reasonable attempt, but VIOLATE exactly one acceptance criterion (e.g. wrong
  default, off-by-one, missing edge case, inverted condition, wrong error trigger, forgotten
  branch);
- be valid Python that imports cleanly (not a syntax error);
- NOT be equivalent to the reference - it must behave differently on at least one input.
Do not simply reproduce the correct reference.

Return JSON {{"distractors": [{{"violates": "one line: the rule this breaks and an input that
exposes it", "edits": [{{"path", "search", "replace"}}]}}]}}. Each "edits" list is a COMPLETE
implementation in the same schema as the reference: "search" is a verbatim unique slice of the
ORIGINAL unmodified file (empty only to create a new file), "replace" is the new text."""
