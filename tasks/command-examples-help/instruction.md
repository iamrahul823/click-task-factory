# Feature: Command examples in help output

Add an `examples` parameter to `click.Command` that accepts a list of example command strings to be displayed in the help output.

## Public API & Behavior

1. **`click.Command`**:
   - The constructor `__init__` must accept an `examples` parameter of type `cabc.Sequence[str] | None`, defaulting to `None`.
   - The instances must expose a `self.examples` attribute, which is the provided sequence or an empty list `[]` if `None` was passed.

2. **Help Formatting**:
   - Add a new method `format_examples(self, ctx: Context, formatter: HelpFormatter) -> None` to `Command`.
   - If `self.examples` is truthy, this method must open a section named `"Examples"` (using `formatter.section(_("Examples"))`) and write each example string using `formatter.write_text(example)`.
   - `Command.format_help` must call `self.format_examples(ctx, formatter)` after calling `self.format_epilog(ctx, formatter)`.
   - The docstring of `format_help` must be updated to include `-   :meth:\`format_examples\`` at the end of its list of called methods.

3. **Decorators**:
   - In `src/click/decorators.py`, update the docstring of the `command` decorator to document the new parameter by adding: `:param examples: A list of example command strings to show in the help output.`

## Usage Examples

```python
import click

@click.command(
    epilog="This is an epilog.",
    examples=[
        "mycmd --foo",
        "mycmd --bar value"
    ]
)
def mycmd():
    pass
```

Expected help output for `mycmd --help` will show the examples at the very bottom, after the epilog:
```
Usage: mycmd [OPTIONS]

Options:
  --help  Show this message and exit.

  This is an epilog.

Examples:
  mycmd --foo
  mycmd --bar value
```

Existing tests under `tests/` are part of the grader. The original test files are restored before grading, and every existing test must still pass.
