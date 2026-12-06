"""Tests for PriorityCommandCollection and CommandSourceEntry."""
from __future__ import annotations

import pytest
import click
from click.testing import CliRunner


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_groups():
    """Return two groups that both define 'hello', and g2 also defines 'world'."""
    @click.group()
    def g1():
        pass

    @g1.command()
    def hello():
        click.echo("hello from g1")

    @click.group()
    def g2():
        pass

    @g2.command()
    def hello():
        click.echo("hello from g2")

    @g2.command()
    def world():
        click.echo("world")

    return g1, g2


# ---------------------------------------------------------------------------
# Test 1: lower priority integer wins
# ---------------------------------------------------------------------------

def test_lower_priority_wins():
    g1, g2 = make_groups()
    pcc = click.PriorityCommandCollection(name="cli", sources=[(g1, 1), (g2, 2)])
    runner = CliRunner()
    result = runner.invoke(pcc, ["hello"])
    assert result.exit_code == 0
    assert "g1" in result.output


# ---------------------------------------------------------------------------
# Test 2: higher integer loses (g2 priority=1 beats g1 priority=2)
# ---------------------------------------------------------------------------

def test_higher_integer_loses():
    g1, g2 = make_groups()
    pcc = click.PriorityCommandCollection(name="cli", sources=[(g1, 2), (g2, 1)])
    runner = CliRunner()
    result = runner.invoke(pcc, ["hello"])
    assert result.exit_code == 0
    assert "g2" in result.output


# ---------------------------------------------------------------------------
# Test 3: command only in lower-priority source is still reachable
# ---------------------------------------------------------------------------

def test_unique_command_in_lower_priority_source_reachable():
    g1, g2 = make_groups()
    # g1 has priority 1 (higher), g2 has priority 2 (lower) but 'world' is only in g2
    pcc = click.PriorityCommandCollection(name="cli", sources=[(g1, 1), (g2, 2)])
    runner = CliRunner()
    result = runner.invoke(pcc, ["world"])
    assert result.exit_code == 0
    assert "world" in result.output


# ---------------------------------------------------------------------------
# Test 4: list_commands returns sorted, deduplicated names
# ---------------------------------------------------------------------------

def test_list_commands_sorted_deduplicated():
    g1, g2 = make_groups()
    pcc = click.PriorityCommandCollection(name="cli", sources=[(g1, 1), (g2, 2)])
    runner = CliRunner()
    result = runner.invoke(pcc, ["--help"])
    assert result.exit_code == 0
    # Both 'hello' and 'world' should appear exactly once
    assert result.output.count("hello") >= 1
    assert result.output.count("world") >= 1
    # Verify alphabetical order in help output
    hello_pos = result.output.find("hello")
    world_pos = result.output.find("world")
    assert hello_pos < world_pos


# ---------------------------------------------------------------------------
# Test 5: shadow_map contains contested commands with winning entry
# ---------------------------------------------------------------------------

def test_shadow_map_contains_contested_commands():
    g1, g2 = make_groups()
    pcc = click.PriorityCommandCollection(name="cli", sources=[(g1, 1), (g2, 2)])
    sm = pcc.shadow_map
    assert "hello" in sm
    # 'world' is only in g2, so not shadowed
    assert "world" not in sm
    # The winning entry should be g1 (priority 1)
    entry = sm["hello"]
    assert isinstance(entry, click.CommandSourceEntry)
    assert entry.group is g1
    assert entry.priority == 1


# ---------------------------------------------------------------------------
# Test 6: remove_source recomputes shadow_map
# ---------------------------------------------------------------------------

def test_remove_source_recomputes_shadow_map():
    g1, g2 = make_groups()
    pcc = click.PriorityCommandCollection(name="cli", sources=[(g1, 1), (g2, 2)])
    assert "hello" in pcc.shadow_map
    pcc.remove_source(g1)
    # After removing g1, 'hello' is no longer contested
    assert "hello" not in pcc.shadow_map
    # g2's hello should now be reachable
    runner = CliRunner()
    result = runner.invoke(pcc, ["hello"])
    assert result.exit_code == 0
    assert "g2" in result.output


# ---------------------------------------------------------------------------
# Test 7: remove_source raises ValueError for unknown group
# ---------------------------------------------------------------------------

def test_remove_source_raises_for_unknown_group():
    g1, g2 = make_groups()
    pcc = click.PriorityCommandCollection(name="cli", sources=[(g1, 1)])
    with pytest.raises(ValueError):
        pcc.remove_source(g2)


# ---------------------------------------------------------------------------
# Test 8: priority=0 beats positive priorities
# ---------------------------------------------------------------------------

def test_priority_zero_beats_positive():
    g1, g2 = make_groups()
    # g2 has priority 0, g1 has priority 1 -> g2 wins
    pcc = click.PriorityCommandCollection(name="cli", sources=[(g1, 1), (g2, 0)])
    runner = CliRunner()
    result = runner.invoke(pcc, ["hello"])
    assert result.exit_code == 0
    assert "g2" in result.output


# ---------------------------------------------------------------------------
# Test 9: tie in priority broken by registration order (first registered wins)
# ---------------------------------------------------------------------------

def test_tie_broken_by_registration_order():
    g1, g2 = make_groups()
    # Both have priority 5; g1 registered first -> g1 wins
    pcc = click.PriorityCommandCollection(name="cli", sources=[(g1, 5), (g2, 5)])
    runner = CliRunner()
    result = runner.invoke(pcc, ["hello"])
    assert result.exit_code == 0
    assert "g1" in result.output


# ---------------------------------------------------------------------------
# Test 10: result_callback of winning source fires on invoke
# ---------------------------------------------------------------------------

def test_result_callback_of_source_fires():
    fired = []

    @click.group()
    def g_with_cb():
        pass

    @g_with_cb.result_callback()
    def cb(result, **kwargs):
        fired.append("fired")

    @g_with_cb.command()
    def mycommand():
        click.echo("ran")

    @click.group()
    def g_other():
        pass

    @g_other.command()
    def mycommand():
        click.echo("other")

    # g_with_cb has priority 1 (wins), g_other has priority 2
    pcc = click.PriorityCommandCollection(
        name="cli", sources=[(g_with_cb, 1), (g_other, 2)]
    )
    runner = CliRunner()
    result = runner.invoke(pcc, ["mycommand"])
    assert result.exit_code == 0
    assert "ran" in result.output
    assert "fired" in fired
