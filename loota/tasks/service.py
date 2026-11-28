"""Restarts or reloads the caddy service after the changes that need it."""

from pyinfra.api import deploy
from pyinfra.operations import systemd
from pyinfra.operations.util import any_changed


@deploy("Caddy service")
def service(unit, env, binary, conf):
    """Restarts on a new binary, unit or caddy.env, reloads on a new Caddyfile alone."""
    systemd.daemon_reload(name="systemd daemon-reload", _if=unit.did_change)

    restart = any_changed(binary, unit, env)

    systemd.service(name="Restart caddy", service="caddy", restarted=True, _if=restart)
    systemd.service(
        name="Reload caddy",
        service="caddy",
        reloaded=True,
        _if=[conf.did_change, lambda: not restart()],
    )
    systemd.service(name="caddy enabled and running", service="caddy", running=True, enabled=True)
