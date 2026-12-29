"""Creates the caddy user and installs the files Caddy reads before it starts."""

from pyinfra import host
from pyinfra.api import deploy
from pyinfra.operations import files, server

from tasks.layout import ENV_FILE, LOCAL_ROOT

HOME_PREFIXES = ("/home/", "/root/", "/run/user/")


@deploy("Caddy user and files")
def caddy_user():
    """Creates the user and its directories, and returns the caddy.env and unit operations."""
    server.user(
        name="caddy system user",
        user="caddy",
        system=True,
        home="/var/lib/caddy",
        create_home=True,
        shell="/usr/sbin/nologin",
        comment="Caddy web server",
    )

    files.directory(name="/var/lib/caddy", path="/var/lib/caddy", user="caddy", group="caddy", mode="0750")
    files.directory(name="/etc/caddy", path="/etc/caddy", user="root", group="root", mode="0755")

    env = files.put(
        name=f"Joker credentials in {ENV_FILE}",
        src=str(LOCAL_ROOT / "caddy.env"),
        dest=ENV_FILE,
        user="root",
        group="caddy",
        mode="0600",
    )

    home_roots = [
        conf["root"]
        for conf in host.data.apps.values()
        if isinstance(conf, dict) and conf.get("root", "").startswith(HOME_PREFIXES)
    ]

    unit = files.template(
        name="systemd unit",
        src=str(LOCAL_ROOT / "templates/caddy.service.j2"),
        dest="/etc/systemd/system/caddy.service",
        mode="0644",
        home_roots=home_roots,
    )

    return env, unit
