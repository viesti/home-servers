"""Validates the new binary and Caddyfile together, then puts both live."""

from pyinfra.api import deploy
from pyinfra.operations import files, server

from tasks.layout import CADDYFILE, ENV_FILE, LOCAL_ROOT, Layout

TEMPLATE = str(LOCAL_ROOT / "templates/Caddyfile.j2")


@deploy("Caddy config")
def caddy_config(lay: Layout):
    """Returns the binary link and Caddyfile operations. A failed validation stops the host here."""
    files.template(name="Candidate Caddyfile", src=TEMPLATE, dest=f"{CADDYFILE}.new", mode="0644")

    server.shell(
        name="caddy validate",
        commands=[
            f"cd /var/lib/caddy && set -a && . {ENV_FILE} && set +a && "
            f"exec runuser -u caddy -- env HOME=/var/lib/caddy {lay.caddy_bin} validate"
            f" --config {CADDYFILE}.new --adapter caddyfile"
        ],
    )

    binary = files.link(name="/usr/local/bin/caddy", path="/usr/local/bin/caddy", target=lay.caddy_bin)
    conf = files.template(name="Caddyfile", src=TEMPLATE, dest=CADDYFILE, mode="0644")

    return binary, conf
