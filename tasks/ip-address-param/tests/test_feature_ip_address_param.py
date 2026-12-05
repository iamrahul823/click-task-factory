import ipaddress
import pytest
import click
from click.testing import CliRunner

def test_ipaddress_default():
    @click.command()
    @click.option("--ip", type=click.IPAddress())
    def cli(ip):
        click.echo(repr(ip))

    runner = CliRunner()
    res = runner.invoke(cli, ["--ip", "192.168.1.1"])
    assert res.exit_code == 0
    assert "IPv4Address('192.168.1.1')" in res.output

    res = runner.invoke(cli, ["--ip", "2001:db8::1"])
    assert res.exit_code == 0
    assert "IPv6Address('2001:db8::1')" in res.output

def test_ipaddress_invalid():
    @click.command()
    @click.option("--ip", type=click.IPAddress())
    def cli(ip):
        pass

    runner = CliRunner()
    res = runner.invoke(cli, ["--ip", "not-an-ip"])
    assert res.exit_code == 2
    assert "'not-an-ip' is not a valid IP address." in res.output

def test_ipaddress_v4_only():
    @click.command()
    @click.option("--ip", type=click.IPAddress(v6=False))
    def cli(ip):
        click.echo(repr(ip))

    runner = CliRunner()
    res = runner.invoke(cli, ["--ip", "192.168.1.1"])
    assert res.exit_code == 0
    assert "IPv4Address('192.168.1.1')" in res.output

    res = runner.invoke(cli, ["--ip", "2001:db8::1"])
    assert res.exit_code == 2
    assert "'2001:db8::1' is an IPv6 address, but only IPv4 is allowed." in res.output

def test_ipaddress_v6_only():
    @click.command()
    @click.option("--ip", type=click.IPAddress(v4=False))
    def cli(ip):
        click.echo(repr(ip))

    runner = CliRunner()
    res = runner.invoke(cli, ["--ip", "2001:db8::1"])
    assert res.exit_code == 0
    assert "IPv6Address('2001:db8::1')" in res.output

    res = runner.invoke(cli, ["--ip", "192.168.1.1"])
    assert res.exit_code == 2
    assert "'192.168.1.1' is an IPv4 address, but only IPv6 is allowed." in res.output

def test_ipaddress_none_allowed():
    with pytest.raises(TypeError, match="At least one of v4 or v6 must be enabled."):
        click.IPAddress(v4=False, v6=False)

def test_ipaddress_already_parsed():
    ip_type = click.IPAddress()
    ipv4 = ipaddress.ip_address("192.168.1.1")
    assert ip_type.convert(ipv4, None, None) == ipv4

    ipv6 = ipaddress.ip_address("2001:db8::1")
    assert ip_type.convert(ipv6, None, None) == ipv6

def test_ipaddress_already_parsed_rejected():
    ip_type_v4 = click.IPAddress(v6=False)
    ipv6 = ipaddress.ip_address("2001:db8::1")
    with pytest.raises(click.BadParameter, match=r"IPv6Address\('2001:db8::1'\) is an IPv6 address, but only IPv4 is allowed\."):
        ip_type_v4.convert(ipv6, None, None)

    ip_type_v6 = click.IPAddress(v4=False)
    ipv4 = ipaddress.ip_address("192.168.1.1")
    with pytest.raises(click.BadParameter, match=r"IPv4Address\('192.168.1.1'\) is an IPv4 address, but only IPv6 is allowed\."):
        ip_type_v6.convert(ipv4, None, None)

def test_ipaddress_repr():
    assert repr(click.IPAddress()) == "IPAddress(v4=True, v6=True)"
    assert repr(click.IPAddress(v4=False)) == "IPAddress(v4=False, v6=True)"

def test_ipaddress_to_info_dict():
    info = click.IPAddress(v4=False).to_info_dict()
    assert info["v4"] is False
    assert info["v6"] is True
    assert info["param_type"] == "IPAddress"
    assert info["name"] == "ip address"
