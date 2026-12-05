import click
import pytest
from click.testing import CliRunner

def test_mutually_exclusive_options_success():
    @click.command()
    @click.option("--foo", mutually_exclusive_with=["bar"])
    @click.option("--bar")
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--foo", "1"])
    assert result.exit_code == 0
    assert "foo=1, bar=None" in result.output

    result = runner.invoke(cli, ["--bar", "2"])
    assert result.exit_code == 0
    assert "foo=None, bar=2" in result.output

def test_mutually_exclusive_options_failure():
    @click.command()
    @click.option("--foo", mutually_exclusive_with=["bar"])
    @click.option("--bar")
    def cli(foo, bar):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--foo", "1", "--bar", "2"])
    assert result.exit_code != 0
    assert "Illegal usage: `--foo` is mutually exclusive with `--bar`." in result.output

def test_mutually_exclusive_with_envvar():
    @click.command()
    @click.option("--foo", mutually_exclusive_with=["bar"], envvar="FOO")
    @click.option("--bar", envvar="BAR")
    def cli(foo, bar):
        pass

    runner = CliRunner()
    # Provided via env var and cmdline
    result = runner.invoke(cli, ["--foo", "1"], env={"BAR": "2"})
    assert result.exit_code != 0
    assert "Illegal usage: `--foo` is mutually exclusive with `--bar`." in result.output

    # Both provided via env var
    result = runner.invoke(cli, [], env={"FOO": "1", "BAR": "2"})
    assert result.exit_code != 0
    assert "Illegal usage: `--foo` is mutually exclusive with `--bar`." in result.output

def test_mutually_exclusive_default_ignored():
    @click.command()
    @click.option("--foo", mutually_exclusive_with=["bar"], default="1")
    @click.option("--bar", default="2")
    def cli(foo, bar):
        click.echo(f"foo={foo}, bar={bar}")

    runner = CliRunner()
    # Defaults should not trigger mutual exclusivity
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert "foo=1, bar=2" in result.output

    # Providing one should not conflict with the default of the other
    result = runner.invoke(cli, ["--foo", "3"])
    assert result.exit_code == 0
    assert "foo=3, bar=2" in result.output

def test_mutually_exclusive_multiple():
    @click.command()
    @click.option("--foo", mutually_exclusive_with=["bar", "baz"])
    @click.option("--bar")
    @click.option("--baz")
    def cli(foo, bar, baz):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--foo", "1", "--baz", "2"])
    assert result.exit_code != 0
    assert "Illegal usage: `--foo` is mutually exclusive with `--baz`." in result.output

def test_mutually_exclusive_to_info_dict():
    @click.command()
    @click.option("--foo", mutually_exclusive_with=["bar"])
    def cli(foo):
        pass

    ctx = click.Context(cli)
    info = cli.get_params(ctx)[0].to_info_dict()
    assert info.get("mutually_exclusive_with") == ["bar"]

def test_mutually_exclusive_resilient_parsing():
    @click.command()
    @click.option("--foo", mutually_exclusive_with=["bar"])
    @click.option("--bar")
    def cli(foo, bar):
        pass

    ctx = click.Context(cli, resilient_parsing=True)
    # Should not raise UsageError
    cli.parse_args(ctx, ["--foo", "1", "--bar", "2"])
    assert ctx.params["foo"] == "1"
    assert ctx.params["bar"] == "2"
