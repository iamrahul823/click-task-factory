# Feature: Mutually Exclusive Options

Add a `mutually_exclusive_with` parameter to `click.Option`. It accepts a sequence of strings representing other parameter names that are mutually exclusive with this option.

## Public API
- `click.Option(..., mutually_exclusive_with: cabc.Sequence[str] | None = None)`
- The attribute `mutually_exclusive_with: list[str]` should be available on the `Option` instance (defaulting to an empty list).
- Include `mutually_exclusive_with` in the dictionary returned by `Option.to_info_dict()` (you may omit it if it is empty to preserve backward compatibility with existing tests).

## Behavior
- During parsing (e.g. at the end of `Command.parse_args`), check if the option and any of its mutually exclusive counterparts are both explicitly provided by the user.
- "Explicitly provided" means their parameter source is `< ParameterSource.DEFAULT_MAP` (i.e. `COMMANDLINE`, `ENVIRONMENT`, or `PROMPT`).
- If both are provided (e.g. via command line, or one via command line and one via environment variable), raise a `click.UsageError`.
- If one or both options are merely taking their default values, do NOT raise an error.
- Skip this check if `ctx.resilient_parsing` is true.
- The error message must be exactly: `"Illegal usage: \`{opt1}\` is mutually exclusive with \`{opt2}\`."` where `{opt1}` and `{opt2}` are the first option strings (e.g. `--foo`) of the respective parameters. If a parameter has no `opts`, fallback to its `name`.

## Examples
```python
import click

@click.command()
@click.option("--foo", mutually_exclusive_with=["bar"])
@click.option("--bar")
def cli(foo, bar):
    click.echo(f"foo={foo}, bar={bar}")
```
- Running `cli --foo 1` outputs `foo=1, bar=None`.
- Running `cli --foo 1 --bar 2` raises `click.UsageError: Illegal usage: \`--foo\` is mutually exclusive with \`--bar\`.`

Existing tests under `tests/` are part of the grader. The original test files are restored before grading, and every existing test must still pass.
