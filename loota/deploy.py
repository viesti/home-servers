"""Builds Caddy with the Joker DNS plugin on Loota and runs it as a systemd service.

Each stage lives in its own module under tasks/ and shows up under its own name in the output.
"""

from pyinfra import config, host

from tasks.caddy_build import caddy_build
from tasks.caddy_config import caddy_config
from tasks.caddy_user import caddy_user
from tasks.cockpit import cockpit
from tasks.firewall import firewall
from tasks.layout import LOCAL_ROOT, layout
from tasks.service import service
from tasks.toolchain import toolchain

config.SUDO = True

if not (LOCAL_ROOT / "caddy.env").exists():
    raise SystemExit(f"{LOCAL_ROOT / 'caddy.env'} is missing; copy caddy.env.example and fill it in")

lay = layout(host.data)

env, unit = caddy_user()
toolchain(lay)
caddy_build(lay)
binary, conf = caddy_config(lay)
service(unit=unit, env=env, binary=binary, conf=conf)
cockpit()
firewall()
