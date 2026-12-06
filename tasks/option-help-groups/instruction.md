# Grouped options in help output

## Motivation
When a command has many options, the help output can become long and difficult to read. Grouping options into logical sections (e.g., "Advanced Options", "Formatting Options") makes the CLI more user-friendly.

## Feature Description
Add a `help_group` parameter to `click.Option` to allow grouping options in the command's help output.

### Public API
- **`click.Option`**: Add a new parameter `help_group: str | None = None` to the `__init__` method.
- **`to_info_dict`**: The dictionary returned by `Option.to_info_dict()` must include the `"help_group"` key with its corresponding value (conditionally, if it is not `None`, to preserve backwards compatibility).

### Behavior Rules
1. **Grouping**: In the command's help output, options must be grouped into separate sections based on their `help_group` string (e.g., 'Advanced Options'), rather than being listed in a single 'Options' list.
2. **Default Group**: Options without a `help_group` (or where it is `None` or empty) must be placed in the default `"Options"` group (using `_("Options")` for translation support).
3. **Section Order**: The order of the option groups in the help output must match the order in which the groups are first encountered when iterating over the command's parameters. For example, if the first parameter belongs to `"Advanced Options"`, that section must appear before the default `"Options"` section.
4. **Empty Default Group**: If all options belong to custom groups and the default `--help` option is disabled (or also assigned to a custom group), the default `"Options"` section must not be rendered at all.
5. **Built-in Options**: The `help_group` parameter must be usable with built-in option decorators like `@click.help_option(..., help_group="...")` and `@click.version_option(..., help_group="...")`.

### Usage Examples

**Example 1: Basic Grouping**
```python
import click

@click.command()
@click.option("--foo", help="foo option")
@click.option("--bar", help_group="Advanced Options", help="bar option")
@click.option("--baz", help_group="Advanced Options", help="baz option")
@click.option("--qux", help="qux option")
def cli(foo, bar, baz, qux):
    pass
```
*Expected Help Output:*
```text
Usage: cli [OPTIONS]

Options:
  --foo TEXT  foo option
  --qux TEXT  qux option
  --help      Show this message and exit.

Advanced Options:
  --bar TEXT  bar option
  --baz TEXT  baz option
```

**Example 2: Custom Group Order and Built-in Options**
```python
import click

@click.command()
@click.option("--bar", help_group="Advanced Options", help="bar option")
@click.option("--foo", help="foo option")
@click.help_option("-h", "--help", help_group="Help Options")
def cli(bar, foo):
    pass
```
*Expected Help Output:*
```text
Usage: cli [OPTIONS]

Advanced Options:
  --bar TEXT  bar option

Options:
  --foo TEXT  foo option

Help Options:
  -h, --help  Show this message and exit.
```

Existing tests under `tests/` are part of the grader. The original test files are restored before grading, and every existing test must still pass.
