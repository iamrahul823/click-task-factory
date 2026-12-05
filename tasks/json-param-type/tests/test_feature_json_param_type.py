import pytest
import click
from click.testing import CliRunner

def test_json_valid_dict():
    @click.command()
    @click.option("--data", type=click.JSON())
    def cli(data):
        click.echo(f"{type(data).__name__}:{data['a']}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--data", '{"a": 42}'])
    assert result.exit_code == 0
    assert result.output == "dict:42\n"

def test_json_valid_list():
    @click.command()
    @click.option("--data", type=click.JSON())
    def cli(data):
        click.echo(f"{type(data).__name__}:{len(data)}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--data", '[1, 2, 3]'])
    assert result.exit_code == 0
    assert result.output == "list:3\n"

def test_json_invalid_string():
    @click.command()
    @click.option("--data", type=click.JSON())
    def cli(data):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--data", 'invalid'])
    assert result.exit_code == 2
    assert "Error: Invalid value for '--data': 'invalid' is not a valid JSON string." in result.output

def test_json_default_value_dict():
    @click.command()
    @click.option("--data", type=click.JSON(), default={"b": 99})
    def cli(data):
        click.echo(f"{type(data).__name__}:{data['b']}")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert result.output == "dict:99\n"

def test_json_name_and_repr():
    json_type = click.JSON()
    assert json_type.name == "json"
    assert repr(json_type) == "JSON"

def test_json_to_info_dict():
    json_type = click.JSON()
    info = json_type.to_info_dict()
    assert info["name"] == "json"
    assert info["param_type"] == "JSON"

def test_json_bytes_input():
    json_type = click.JSON()
    result = json_type.convert(b'{"a": 1}', None, None)
    assert result == {"a": 1}

def test_json_argument():
    @click.command()
    @click.argument("data", type=click.JSON())
    def cli(data):
        click.echo(f"{type(data).__name__}:{data}")

    runner = CliRunner()
    result = runner.invoke(cli, ['"string_val"'])
    assert result.exit_code == 0
    assert result.output == "str:string_val\n"
