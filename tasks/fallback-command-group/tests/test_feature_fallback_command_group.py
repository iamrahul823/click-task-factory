import click
from click.testing import CliRunner

def test_fallback_group_known_command():
    @click.group(cls=click.FallbackGroup, fallback_command="fallback")
    def cli():
        pass

    @cli.command()
    def known():
        click.echo("known command")

    @cli.command()
    @click.argument("name")
    def fallback(name):
        click.echo(f"fallback: {name}")

    runner = CliRunner()
    result = runner.invoke(cli, ["known"])
    assert result.exit_code == 0
    assert result.output == "known command\n"

def test_fallback_group_unknown_command():
    @click.group(cls=click.FallbackGroup, fallback_command="fallback")
    def cli():
        pass

    @cli.command()
    def known():
        click.echo("known command")

    @cli.command()
    @click.argument("name")
    def fallback(name):
        click.echo(f"fallback: {name}")

    runner = CliRunner()
    result = runner.invoke(cli, ["unknown"])
    assert result.exit_code == 0
    assert result.output == "fallback: unknown\n"

def test_fallback_group_unknown_command_with_args():
    @click.group(cls=click.FallbackGroup, fallback_command="fallback")
    def cli():
        pass

    @cli.command()
    @click.argument("name")
    @click.argument("extra", required=False)
    def fallback(name, extra):
        click.echo(f"fallback: {name} {extra}")

    runner = CliRunner()
    result = runner.invoke(cli, ["unknown", "extra_arg"])
    assert result.exit_code == 0
    assert result.output == "fallback: unknown extra_arg\n"

def test_fallback_group_no_fallback_command():
    @click.group(cls=click.FallbackGroup)
    def cli():
        pass

    @cli.command()
    def known():
        click.echo("known command")

    runner = CliRunner()
    result = runner.invoke(cli, ["unknown"])
    assert result.exit_code == 2
    assert "No such command 'unknown'." in result.output

def test_fallback_group_invalid_fallback_command():
    @click.group(cls=click.FallbackGroup, fallback_command="missing")
    def cli():
        pass

    @cli.command()
    def known():
        click.echo("known command")

    runner = CliRunner()
    result = runner.invoke(cli, ["unknown"])
    assert result.exit_code == 2
    assert "No such command 'unknown'." in result.output

def test_fallback_group_help_option():
    @click.group(cls=click.FallbackGroup, fallback_command="fallback")
    def cli():
        pass

    @cli.command()
    @click.argument("name")
    def fallback(name):
        click.echo(f"fallback: {name}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Show this message and exit." in result.output

def test_fallback_group_unknown_option():
    @click.group(cls=click.FallbackGroup, fallback_command="fallback")
    def cli():
        pass

    @cli.command()
    @click.argument("name")
    def fallback(name):
        click.echo(f"fallback: {name}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--unknown"])
    assert result.exit_code == 2
    assert "No such option '--unknown'." in result.output

def test_fallback_group_missing_command():
    @click.group(cls=click.FallbackGroup, fallback_command="fallback", no_args_is_help=False)
    def cli():
        pass

    @cli.command()
    @click.argument("name")
    def fallback(name):
        click.echo(f"fallback: {name}")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 2
    assert "Missing command." in result.output
