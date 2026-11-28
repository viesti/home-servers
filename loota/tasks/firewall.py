"""Opens HTTP and HTTPS in ufw, which drops everything it has no rule for."""

from pyinfra import host
from pyinfra.api import deploy
from pyinfra.facts.server import Command, Which
from pyinfra.operations import server

HTTPS_RULE = "ufw allow 80,443/tcp"


@deploy("Firewall")
def firewall():
    """Adds the rule when ufw is installed and does not list it yet."""
    server.shell(
        name="ufw allows HTTP and HTTPS",
        commands=[HTTPS_RULE],
        _if=lambda: (
            host.get_fact(Which, command="ufw") is not None
            and HTTPS_RULE
            not in host.get_fact(Command, command="ufw show added", _sudo=True)
        ),
    )
