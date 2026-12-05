import click
from click.testing import CliRunner

def test_command_examples():
    @click.command(examples=["mycmd --foo", "mycmd --bar"])
    def cli():
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Examples:\n" in result.output
    assert "  mycmd --foo\n" in result.output
    assert "  mycmd --bar\n" in result.output

def test_command_no_examples():
    @click.command(examples=None)
    def cli():
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Examples:" not in result.output

def test_group_examples():
    @click.group(examples=["mygroup --help"])
    def cli():
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Examples:\n" in result.output
    assert "  mygroup --help\n" in result.output

def test_command_empty_examples_list():
    @click.command(examples=[])
    def cli():
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Examples:" not in result.output

def test_command_examples_with_epilog():
    @click.command(epilog="This is an epilog.", examples=["mycmd run"])
    def cli():
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    epilog_idx = result.output.find("This is an epilog.")
    examples_idx = result.output.find("Examples:")
    assert epilog_idx != -1
    assert examples_idx != -1
    assert epilog_idx < examples_idx

def test_command_examples_attribute():
    @click.command(examples=["example 1"])
    def cli():
        pass
    
    assert cli.examples == ["example 1"]

def test_command_examples_tuple():
    @click.command(examples=("mycmd --foo",))
    def cli():
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert "Examples:\n" in result.output
    assert "  mycmd --foo\n" in result.output
