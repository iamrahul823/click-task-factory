import click
from click.testing import CliRunner

def test_help_groups_basic():
    @click.command()
    @click.option("--foo", help="foo option")
    @click.option("--bar", help_group="Advanced Options", help="bar option")
    @click.option("--baz", help_group="Advanced Options", help="baz option")
    @click.option("--qux", help="qux option")
    def cli(foo, bar, baz, qux):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    help_text = result.output
    
    assert "\nOptions:\n" in help_text
    assert "\nAdvanced Options:\n" in help_text
    
    options_idx = help_text.find("\nOptions:\n")
    advanced_idx = help_text.find("\nAdvanced Options:\n")
    
    assert options_idx < advanced_idx
    
    options_section = help_text[options_idx:advanced_idx]
    advanced_section = help_text[advanced_idx:]
    
    assert "--foo" in options_section
    assert "--qux" in options_section
    assert "--help" in options_section
    assert "--bar" not in options_section
    assert "--baz" not in options_section
    
    assert "--bar" in advanced_section
    assert "--baz" in advanced_section
    assert "--foo" not in advanced_section
    assert "--qux" not in advanced_section

def test_help_groups_order():
    @click.command()
    @click.option("--bar", help_group="Advanced Options", help="bar option")
    @click.option("--foo", help="foo option")
    def cli(bar, foo):
        pass

    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    help_text = result.output
    
    advanced_idx = help_text.find("\nAdvanced Options:\n")
    options_idx = help_text.find("\nOptions:\n")
    
    assert advanced_idx < options_idx

def test_help_groups_only_custom():
    @click.command(add_help_option=False, no_args_is_help=True)
    @click.option("--bar", help_group="Advanced Options", help="bar option")
    def cli(bar):
        pass

    runner = CliRunner()
    result = runner.invoke(cli)
    help_text = result.output
    
    assert "\nAdvanced Options:\n" in help_text
    assert "\nOptions:\n" not in help_text

def test_help_option_group():
    @click.command(no_args_is_help=True)
    @click.help_option("-h", "--help", help_group="Help Options")
    def cli():
        pass

    runner = CliRunner()
    result = runner.invoke(cli)
    help_text = result.output
    
    assert "\nHelp Options:\n" in help_text
    assert "\nOptions:\n" not in help_text

def test_version_option_group():
    @click.command(no_args_is_help=True)
    @click.version_option("1.0", help_group="Help Options")
    def cli():
        pass

    runner = CliRunner()
    result = runner.invoke(cli)
    help_text = result.output
    
    assert "\nHelp Options:\n" in help_text

def test_to_info_dict():
    opt = click.Option(["--foo"], help_group="Advanced")
    info = opt.to_info_dict()
    assert info.get("help_group") == "Advanced"

def test_help_groups_empty_string():
    @click.command(no_args_is_help=True)
    @click.option("--foo", help_group="", help="foo option")
    def cli(foo):
        pass

    runner = CliRunner()
    result = runner.invoke(cli)
    help_text = result.output
    
    assert "\nOptions:\n" in help_text
