# Implement `FallbackGroup` in `click`

We need a new `click.FallbackGroup` class that extends `click.Group` and accepts a `fallback_command` name. If a user invokes an unknown command, instead of raising a `UsageError` / `NoSuchCommand`, the group should route the execution to the fallback command and pass the unknown command name as the first argument.

## Requirements

1. **Public API**:
   - Create `click.FallbackGroup` inheriting from `click.Group`.
   - It must be importable from `click` (i.e. `from click import FallbackGroup`).
   - Its `__init__` should accept a `fallback_command: str | None = None` keyword argument, and store it as an attribute.
   - It should override `resolve_command` to implement the fallback behavior.

2. **Behavior**:
   - When a command is invoked, the group should first try to find it normally (including token normalization if configured).
   - If the command is not found, and `fallback_command` is set, and the fallback command exists in the group, it should route execution to the fallback command.
   - The unknown command name must be passed as the first argument to the fallback command (i.e. it remains in the `args` list so the fallback command parses it as a positional argument).
   - If `fallback_command` is not set, or the fallback command itself is not found in the group, it should retain the default `Group` behavior (raising `NoSuchCommand` / `UsageError`).
   - Standard group options (like `--help` or unknown options) should still be handled by the group's `parse_args` before `resolve_command` is called.
   - If no command is provided at all (empty args) and `no_args_is_help=False`, it should retain the default behavior (e.g. raising "Missing command.").

## Examples

```python
import click

@click.group(cls=click.FallbackGroup, fallback_command="fallback", no_args_is_help=False)
def cli():
    pass

@cli.command()
def known():
    click.echo("known command")

@cli.command()
@click.argument("name")
def fallback(name):
    click.echo(f"fallback: {name}")
```

- `cli(["known"])` -> outputs `"known command\n"`
- `cli(["unknown"])` -> outputs `"fallback: unknown\n"`
- `cli(["--unknown"])` -> raises `NoSuchOption` ("No such option '--unknown'.")
- `cli([])` -> raises `UsageError` ("Missing command.")

Existing tests under `tests/` are part of the grader. The original test files are restored before grading, and every existing test must still pass.
