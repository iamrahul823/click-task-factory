Add an `abort_with` method to `click.Context` to simplify aborting execution with a custom message and exit code.

The method should have the following signature:
`abort_with(self, message: str, code: int = 1) -> t.NoReturn`

Behavior:
1. It prints the `message` to standard error (using `click.echo(..., err=True)`).
2. It exits the application with the given `code` by calling `self.exit(code)` (which raises `click.exceptions.Exit` and runs context teardown).

Usage example:
```python
import click

@click.command()
@click.pass_context
def cli(ctx):
    ctx.abort_with("Something went wrong!", code=2)
```
Expected output on stderr: `Something went wrong!\n`
Expected exit code: `2`
