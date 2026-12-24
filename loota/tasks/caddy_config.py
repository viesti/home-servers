"""Validates the new binary and Caddyfile together, then puts both live."""

from pyinfra.api import deploy
from pyinfra.operations import files, server

from tasks.layout import CADDYFILE, ENV_FILE, LOCAL_ROOT, WWW_ROOT, Layout

TEMPLATE = str(LOCAL_ROOT / "templates/Caddyfile.j2")
INDEX_TEMPLATE = str(LOCAL_ROOT / "templates/index.html.j2")


@deploy("Caddy config")
def caddy_config(lay: Layout):
    """Returns the binary link and Caddyfile operations. A failed validation stops the host here."""
    files.directory(name=WWW_ROOT, path=WWW_ROOT, user="root", group="root", mode="0755")
    files.template(name="Index page", src=INDEX_TEMPLATE, dest=f"{WWW_ROOT}/index.html", mode="0644")

    files.template(
        name="Candidate Caddyfile",
        src=TEMPLATE,
        dest=f"{CADDYFILE}.new",
        mode="0644",
        www_root=WWW_ROOT,
    )

    server.shell(
        name="caddy validate",
        commands=[
            f"cd /var/lib/caddy && set -a && . {ENV_FILE} && set +a && "
            f"exec runuser -u caddy -- env HOME=/var/lib/caddy {lay.caddy_bin} validate"
            f" --config {CADDYFILE}.new --adapter caddyfile"
        ],
    )

    binary = files.link(name="/usr/local/bin/caddy", path="/usr/local/bin/caddy", target=lay.caddy_bin)
    conf = files.template(
        name="Caddyfile",
        src=TEMPLATE,
        dest=CADDYFILE,
        mode="0644",
        www_root=WWW_ROOT,
    )

    return binary, conf
