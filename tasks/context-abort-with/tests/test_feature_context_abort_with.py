import click
import pytest
from click.testing import CliRunner
from click.exceptions import Exit

def test_abort_with_default_code():
    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.abort_with("Custom abort message")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 1
    assert result.output == "Custom abort message\n"

def test_abort_with_custom_code():
    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.abort_with("Another message", code=42)

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 42
    assert result.output == "Another message\n"

def test_abort_with_zero_code():
    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.abort_with("Success message", code=0)

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert result.output == "Success message\n"

def test_abort_with_stderr(monkeypatch):
    @click.command()
    @click.pass_context
    def cli(ctx):
        ctx.abort_with("Error occurred", code=3)

    err_called = False
    original_echo = click.core.echo
    def mock_echo(*args, **kwargs):
        nonlocal err_called
        if kwargs.get("err"):
            err_called = True
        original_echo(*args, **kwargs)

    monkeypatch.setattr(click.core, "echo", mock_echo)

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 3
    assert result.output == "Error occurred\n"
    assert err_called is True

def test_abort_with_closes_context():
    closed = False

    @click.command()
    @click.pass_context
    def cli(ctx):
        def cleanup():
            nonlocal closed
            closed = True

        ctx.call_on_close(cleanup)
        ctx.abort_with("Closing", code=2)

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 2
    assert closed is True

def test_abort_with_raises_exit():
    ctx = click.Context(click.Command("test"))
    with pytest.raises(Exit) as exc_info:
        ctx.abort_with("Direct call", code=5)
    
    assert exc_info.value.exit_code == 5
