import click
from click.testing import CliRunner

def test_required_if_missing():
    @click.command()
    @click.option('--opt1')
    @click.option('--opt2', required_if='opt1')
    def cli(opt1, opt2):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ['--opt1', 'foo'])
    assert result.exit_code != 0
    assert "Missing option '--opt2'." in result.output

def test_required_if_provided():
    @click.command()
    @click.option('--opt1')
    @click.option('--opt2', required_if='opt1')
    def cli(opt1, opt2):
        click.echo(f"{opt1} {opt2}")

    runner = CliRunner()
    result = runner.invoke(cli, ['--opt1', 'foo', '--opt2', 'bar'])
    assert result.exit_code == 0
    assert "foo bar" in result.output

def test_required_if_not_triggered():
    @click.command()
    @click.option('--opt1')
    @click.option('--opt2', required_if='opt1')
    def cli(opt1, opt2):
        click.echo("success")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert "success" in result.output

def test_required_if_bool_flag_missing():
    @click.command()
    @click.option('--opt1')
    @click.option('--opt2/--no-opt2', is_flag=True, required_if='opt1')
    def cli(opt1, opt2):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ['--opt1', 'foo'])
    assert result.exit_code != 0
    assert "Missing option '--opt2'." in result.output

def test_required_if_bool_flag_provided():
    @click.command()
    @click.option('--opt1')
    @click.option('--opt2/--no-opt2', is_flag=True, required_if='opt1')
    def cli(opt1, opt2):
        click.echo(f"{opt2}")

    runner = CliRunner()
    result = runner.invoke(cli, ['--opt1', 'foo', '--opt2'])
    assert result.exit_code == 0
    assert "True" in result.output

    result2 = runner.invoke(cli, ['--opt1', 'foo', '--no-opt2'])
    assert result2.exit_code == 0
    assert "False" in result2.output

def test_required_if_envvar():
    @click.command()
    @click.option('--opt1', envvar='OPT1')
    @click.option('--opt2', required_if='opt1')
    def cli(opt1, opt2):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, [], env={'OPT1': 'foo'})
    assert result.exit_code != 0
    assert "Missing option '--opt2'." in result.output

def test_required_if_target_has_default():
    @click.command()
    @click.option('--opt1')
    @click.option('--opt2', default='bar', required_if='opt1')
    def cli(opt1, opt2):
        click.echo(f"{opt2}")

    runner = CliRunner()
    result = runner.invoke(cli, ['--opt1', 'foo'])
    assert result.exit_code == 0
    assert "bar" in result.output

def test_required_if_trigger_has_default():
    @click.command()
    @click.option('--opt1', default='foo')
    @click.option('--opt2', required_if='opt1')
    def cli(opt1, opt2):
        click.echo("success")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert "success" in result.output
