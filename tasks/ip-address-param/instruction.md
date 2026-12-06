Implement a new `IPAddress` parameter type in `click` that validates and converts input strings into `ipaddress.IPv4Address` or `ipaddress.IPv6Address` objects.

The new class `IPAddress` should be importable from `click` and `click.types`. It should inherit from `ParamType` and its `name` attribute should be `"ip address"`.

The constructor should have the signature:
`def __init__(self, v4: bool = True, v6: bool = True) -> None:`
- `v4`: Allow IPv4 addresses. Defaults to `True`.
- `v6`: Allow IPv6 addresses. Defaults to `True`.
If both `v4` and `v6` are `False`, raise a `TypeError` with the message: `"At least one of v4 or v6 must be enabled."`

The `convert` method should parse the input using `ipaddress.ip_address`.
- If the input is invalid, raise a `BadParameter` (via `self.fail`) with the message: `"{value!r} is not a valid IP address."`
- If the input is an IPv4 address but `v4` is `False`, raise a `BadParameter` with the message: `"{value!r} is an IPv4 address, but only IPv6 is allowed."`
- If the input is an IPv6 address but `v6` is `False`, raise a `BadParameter` with the message: `"{value!r} is an IPv6 address, but only IPv4 is allowed."`
- If the input is already an `ipaddress.IPv4Address` or `ipaddress.IPv6Address` object, it should be validated against the `v4` and `v6` rules and returned directly.

The `__repr__` method should return `"IPAddress(v4={self.v4}, v6={self.v6})"`.

Also implement a `to_info_dict` method that returns an `IPAddressInfoDict` (a `TypedDict` inheriting from `ParamTypeInfoDict` with `v4: bool` and `v6: bool` keys).

**Important**: Do not import `ipaddress` at the top level of `click.types` (except under `if t.TYPE_CHECKING:`), as `click` has strict import time constraints. Import it lazily inside the `convert` method.

Examples:
```python
import click

@click.command()
@click.option("--ip", type=click.IPAddress())
def cli(ip):
    click.echo(repr(ip))
```
Input: `--ip 192.168.1.1`
Output: `IPv4Address('192.168.1.1')`

Input: `--ip ::1`
Output: `IPv6Address('::1')`

Existing tests under `tests/` are part of the grader. The original test files are restored before grading, and every existing test must still pass.
