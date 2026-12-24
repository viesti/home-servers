"""Opens the ports configured in group_data in ufw, which drops everything it has no rule for."""

from collections.abc import Mapping

from pyinfra import host
from pyinfra.api import deploy
from pyinfra.facts.server import Command, Which
from pyinfra.operations import server

ALLOWED_ACTIONS = {"allow", "deny", "reject", "limit"}
ALLOWED_PROTOS = {"tcp", "udp", "any"}
ALLOWED_KEYS = {"port", "ports", "proto", "action"}


def _validate_port(port) -> str:
    """Validates a port number or 'start:end' range and returns its ufw string form."""
    if isinstance(port, int) and not isinstance(port, bool):
        if 1 <= port <= 65535:
            return str(port)
        raise ValueError(f"port out of range: {port}")

    if isinstance(port, str) and ":" in port:
        parts = port.split(":")
        if len(parts) == 2 and all(p.isdigit() for p in parts):
            start, end = int(parts[0]), int(parts[1])
            if 1 <= start < end <= 65535:
                return f"{start}:{end}"
        raise ValueError(f"invalid port range: {port!r}")

    raise ValueError(f"invalid port: {port!r}")


def ufw_rule(name: str, conf) -> str:
    """Builds the canonical `ufw ...` command matching `ufw show added` for one rule."""
    if not isinstance(name, str) or not name or "'" in name or any(ord(c) < 32 for c in name):
        raise ValueError(f"invalid firewall rule name: {name!r}")

    if isinstance(conf, Mapping):
        unknown = set(conf) - ALLOWED_KEYS
        if unknown:
            raise ValueError(f"firewall rule {name!r} has unknown keys: {sorted(unknown)}")
        has_port, has_ports = "port" in conf, "ports" in conf
        if has_port == has_ports:
            raise ValueError(f"firewall rule {name!r} must set exactly one of 'port' or 'ports'")
        raw_ports = [conf["port"]] if has_port else conf["ports"]
        if not isinstance(raw_ports, (list, tuple)) or not raw_ports:
            raise ValueError(f"firewall rule {name!r} 'ports' must be a non-empty list")
        proto = conf.get("proto", "tcp")
        action = conf.get("action", "allow")
    elif isinstance(conf, (list, tuple)):
        if not conf:
            raise ValueError(f"firewall rule {name!r} must list at least one port")
        raw_ports = conf
        proto = "tcp"
        action = "allow"
    else:
        raw_ports = [conf]
        proto = "tcp"
        action = "allow"

    if action not in ALLOWED_ACTIONS:
        raise ValueError(f"firewall rule {name!r} has invalid action {action!r}")

    proto = "any" if proto is None else proto
    if proto not in ALLOWED_PROTOS:
        raise ValueError(f"firewall rule {name!r} has invalid proto {proto!r}")

    ports = [_validate_port(p) for p in raw_ports]
    port_spec = ",".join(ports)

    if proto == "any" and (len(ports) > 1 or ":" in port_spec):
        raise ValueError(f"firewall rule {name!r}: multiport or range rules require proto 'tcp' or 'udp'")

    target = f"{port_spec}/{proto}" if proto != "any" else port_spec
    return f"ufw {action} {target} comment '{name}'"


def _missing_rule(rule: str):
    """Returns an `_if` check that is true when ufw is installed and does not list `rule`."""
    def check():
        if host.get_fact(Which, command="ufw") is None:
            return False
        added = host.get_fact(Command, command="ufw show added", _sudo=True) or ""
        return rule not in {line.strip() for line in added.splitlines()}

    return check


@deploy("Firewall")
def firewall():
    """Adds each configured rule when ufw is installed and does not list it yet."""
    for name, conf in host.data.firewall_rules.items():
        rule = ufw_rule(name, conf)
        server.shell(
            name=f"ufw: {name} ({rule.removeprefix('ufw ')})",
            commands=[rule],
            _if=_missing_rule(rule),
        )
