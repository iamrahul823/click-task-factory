import pytest
import click
from click.testing import CliRunner

def test_alias_group_invoke_alias():
    @click.group(cls=click.AliasGroup, aliases={"co": "checkout"})
    def cli():
        pass

    @cli.command()
    def checkout():
        click.echo("checkout executed")

    runner = CliRunner()
    result = runner.invoke(cli, ["co"])
    assert result.exit_code == 0
    assert result.output == "checkout executed\n"

def test_alias_group_invoke_actual_name():
    @click.group(cls=click.AliasGroup, aliases={"co": "checkout"})
    def cli():
        pass

    @cli.command()
    def checkout():
        click.echo("checkout executed")

    runner = CliRunner()
    result = runner.invoke(cli, ["checkout"])
    assert result.exit_code == 0
    assert result.output == "checkout executed\n"

def test_alias_group_help_output_clean():
    @click.group(cls=click.AliasGroup, aliases={"my_alias": "checkout"})
    def cli():
        pass

    @cli.command()
    def checkout():
        """Checkout command."""
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "checkout" in result.output
    assert "my_alias" not in result.output

def test_alias_group_alias_help_shows_actual_name():
    @click.group(cls=click.AliasGroup, aliases={"co": "checkout"})
    def cli():
        pass

    @cli.command()
    def checkout():
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["co", "--help"])
    assert result.exit_code == 0
    assert "Usage: cli checkout" in result.output

def test_alias_group_invalid_alias_target():
    @click.group(cls=click.AliasGroup, aliases={"co": "checkout"})
    def cli():
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["co"])
    assert result.exit_code == 2
    assert "No such command 'co'." in result.output

def test_alias_group_non_existent_command():
    @click.group(cls=click.AliasGroup, aliases={"co": "checkout"})
    def cli():
        pass

    @cli.command()
    def checkout():
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["invalid"])
    assert result.exit_code == 2
    assert "No such command 'invalid'." in result.output

def test_alias_group_multiple_aliases():
    @click.group(cls=click.AliasGroup, aliases={"co": "checkout", "ci": "commit"})
    def cli():
        pass

    @cli.command()
    def checkout():
        click.echo("checkout")

    @cli.command()
    def commit():
        click.echo("commit")

    runner = CliRunner()
    result1 = runner.invoke(cli, ["co"])
    assert result1.output == "checkout\n"
    
    result2 = runner.invoke(cli, ["ci"])
    assert result2.output == "commit\n"

def test_alias_group_no_aliases():
    @click.group(cls=click.AliasGroup)
    def cli():
        pass

    @cli.command()
    def checkout():
        click.echo("checkout")

    runner = CliRunner()
    result = runner.invoke(cli, ["checkout"])
    assert result.exit_code == 0
    assert result.output == "checkout\n"

def test_alias_group_direct_instantiation():
    def checkout_callback():
        click.echo("checkout")
        
    checkout_cmd = click.Command("checkout", callback=checkout_callback)
    cli = click.AliasGroup("cli", commands={"checkout": checkout_cmd}, aliases={"co": "checkout"})
    
    runner = CliRunner()
    result = runner.invoke(cli, ["co"])
    assert result.exit_code == 0
    assert result.output == "checkout\n"
