# Command group with aliases

Implement a new `click.AliasGroup` class that extends `click.Group` to support command aliases. 

## Motivation
Users often want to provide short aliases for frequently used commands (e.g., `co` for `checkout`). However, adding these aliases as separate commands clutters the help output. `AliasGroup` solves this by mapping aliases to existing commands transparently.

## Public API
- **Name**: `AliasGroup`
- **Location**: Importable from `click` (e.g., `from click import AliasGroup`) and implemented in `src/click/core.py`.
- **Signature**: `AliasGroup` should have the exact same `__init__` signature as `Group`, but it also extracts `aliases` from `**kwargs`.
  `aliases` is a `dict[str, str] | None` defaulting to `None`.

## Behavior Rules
1. **Invoke by alias**: When an alias is invoked, it executes the target command.
2. **Invoke by actual name**: The target command can still be invoked by its actual name.
3. **Clean help output**: Aliases must not appear in the group's help output (the list of commands).
4. **Help usage string**: When an alias is invoked with `--help`, the usage string must display the actual command name, not the alias (e.g., `Usage: cli checkout`).
5. **Invalid alias target**: If an alias points to a non-existent command, it should fail with `NoSuchCommand` displaying the invoked alias (e.g., `No such command 'co'.`).
6. **Non-existent command**: If an invalid command/alias is provided, it should fail with `NoSuchCommand` displaying the invoked name (e.g., `No such command 'invalid'.`).
7. **Multiple aliases**: Multiple aliases can be provided and must work independently.
8. **No aliases**: If `aliases` is not provided or is `None`, the group must function as a normal `Group`.
9. **Direct instantiation**: `AliasGroup` must work when instantiated directly (e.g., `AliasGroup(name="cli", commands={...}, aliases={...})`).

## Usage Examples

```python
import click

@click.group(cls=click.AliasGroup, aliases={"co": "checkout"})
def cli():
    pass

@cli.command()
def checkout():
    click.echo("checkout executed")
```

**Output when invoking alias:**
```
$ cli co
checkout executed
```

**Output when invoking alias with help:**
```
$ cli co --help
Usage: cli checkout [OPTIONS]
...
```

**Output when invoking invalid command:**
```
$ cli invalid
Usage: cli [OPTIONS] COMMAND [ARGS]...
Try 'cli --help' for help.

Error: No such command 'invalid'.
```

Existing tests under `tests/` are part of the grader. The original test files are restored before grading, and every existing test must still pass.
