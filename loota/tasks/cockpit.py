"""Configures Cockpit to listen on loopback only and accept proxied traffic from Caddy."""

from pyinfra.api import deploy
from pyinfra.operations import files, server, systemd

from tasks.layout import LOCAL_ROOT

CONF_TEMPLATE = str(LOCAL_ROOT / "templates/cockpit.conf.j2")
LISTEN_TEMPLATE = str(LOCAL_ROOT / "templates/cockpit-listen.conf.j2")
COCKPIT_CONF = "/etc/cockpit/cockpit.conf"
SOCKET_DROPIN_DIR = "/etc/systemd/system/cockpit.socket.d"
SOCKET_DROPIN = f"{SOCKET_DROPIN_DIR}/listen.conf"


@deploy("Cockpit")
def cockpit():
    """Installs cockpit.conf and the loopback-only cockpit.socket drop-in, restarting if active."""
    files.directory(name="/etc/cockpit", path="/etc/cockpit", user="root", group="root", mode="0755")
    files.directory(name=SOCKET_DROPIN_DIR, path=SOCKET_DROPIN_DIR, user="root", group="root", mode="0755")

    conf = files.template(name="cockpit.conf", src=CONF_TEMPLATE, dest=COCKPIT_CONF, mode="0644")
    listen = files.template(name="cockpit.socket listen.conf", src=LISTEN_TEMPLATE, dest=SOCKET_DROPIN, mode="0644")

    systemd.daemon_reload(name="systemd daemon-reload (cockpit)", _if=listen.did_change)

    server.shell(
        name="Restart cockpit.socket if active",
        commands=["if systemctl is-active --quiet cockpit.socket; then systemctl restart cockpit.socket; fi"],
        _if=listen.did_change,
    )

    server.shell(
        name="Restart cockpit.service if active",
        commands=["if systemctl is-active --quiet cockpit.service; then systemctl restart cockpit.service; fi"],
        _if=conf.did_change,
    )
