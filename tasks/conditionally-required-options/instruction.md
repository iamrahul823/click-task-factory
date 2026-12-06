Add a `required_if` parameter to `click.Option`.

Motivation: Sometimes an option should only be required if another specific parameter is provided by the user.

API:
- `click.Option` accepts a new keyword argument `required_if: str | None = None`.
- It takes the name of another parameter.

Behavior:
- If the specified other parameter is provided by the user (e.g. via command line, prompt, or environment variable), this option becomes required.
- If this option is missing, it must raise a `UsageError` (specifically `click.exceptions.MissingParameter`) which formats as `"Missing option '<hint>'."`.
- If the other parameter is NOT provided by the user (e.g. it is missing, or it uses its default value, or it comes from `default_map`), this option is NOT required.
- If this option has an explicit default value, it is not considered missing.
- This must work correctly for all option types, including boolean flags (e.g. `is_flag=True`). For boolean flags, if the user does not provide the flag and it has no explicit default, it is considered missing and should raise the error if the `required_if` condition is met.

Usage Examples:
```python
import click

@click.command()
@click.option('--opt1')
@click.option('--opt2', required_if='opt1')
def cli(opt1, opt2):
    click.echo(f"opt1={opt1} opt2={opt2}")
```
- `cli --opt1 foo` -> Error: `Missing option '--opt2'.`
- `cli --opt1 foo --opt2 bar` -> Output: `opt1=foo opt2=bar`
- `cli` -> Output: `opt1=None opt2=None`

Existing tests under `tests/` are part of the grader. The original test files are restored before grading, and every existing test must still pass.
