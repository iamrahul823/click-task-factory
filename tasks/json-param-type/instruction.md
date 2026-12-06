Implement a new `click.JSON` parameter type that parses a JSON-formatted string into a Python object.

Motivation: Allow commands to easily accept complex data structures via JSON strings.

Public API:
- Add a new class `JSON` inheriting from `ParamType[t.Any]` in `src/click/types.py`.
- Add a new TypedDict `JSONInfoDict` inheriting from `ParamTypeInfoDict` in `src/click/types.py` (it can be empty).
- Export `JSON` in `src/click/__init__.py`.

Behavior Rules:
1. `JSON.name` must be `"json"`.
2. `JSON.to_info_dict()` must return a `JSONInfoDict`.
3. `JSON.convert()` must use the standard library `json` module to parse the input.
4. `json` must be imported lazily inside `convert()` to comply with `click`'s lazy import policy (do not put `import json` at the top of the file).
5. If the input `value` is not a string, bytes, or bytearray (e.g. it is already a parsed dict/list from a default value), `convert()` must return it unchanged.
6. If `json.loads()` raises a `json.JSONDecodeError`, `convert()` must call `self.fail()` with the exact error message: `"{value!r} is not a valid JSON string."` (formatted with the invalid value).
7. `repr(JSON())` should return `"JSON"`.

Usage Examples:
```python
import click

@click.command()
@click.option('--data', type=click.JSON())
def cli(data):
    click.echo(type(data).__name__)
    click.echo(data)

# Expected output for `--data '{"a": 1}'`:
# dict
# {'a': 1}

# Expected output for `--data 'invalid'`:
# Usage: cli [OPTIONS]
# Try 'cli --help' for help.
# Error: Invalid value for '--data': 'invalid' is not a valid JSON string.
```

Existing tests under `tests/` are part of the grader. The original test files are restored before grading, and every existing test must still pass.
