"""Paths and build environment on Loota, derived from the pinned versions in group_data."""

from dataclasses import dataclass
from pathlib import Path

from pyinfra import host
from pyinfra.facts.files import File

LOCAL_ROOT = Path(__file__).resolve().parent.parent
BUILD_ROOT = "/opt/caddy-build"
CADDYFILE = "/etc/caddy/Caddyfile"
ENV_FILE = "/etc/caddy/caddy.env"
WWW_ROOT = "/var/www/loota"


@dataclass(frozen=True)
class Layout:
    """Holds one host's pinned versions and the paths derived from them."""

    go_version: str
    go_sha256: str
    xcaddy_version: str
    govulncheck_version: str
    caddy_version: str
    joker_plugin: str
    joker_rev: str

    @property
    def go_root(self):
        return f"{BUILD_ROOT}/go{self.go_version}"

    @property
    def go_env(self):
        return {
            "PATH": f"{self.go_root}/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
            "GOPATH": f"{BUILD_ROOT}/gopath",
            "GOCACHE": f"{BUILD_ROOT}/cache",
            "GOTOOLCHAIN": "local",
            "CGO_ENABLED": "0",
        }

    @property
    def go_tarball(self):
        return f"{BUILD_ROOT}/go{self.go_version}.linux-amd64.tar.gz"

    @property
    def xcaddy(self):
        return f"{BUILD_ROOT}/tools/xcaddy-{self.xcaddy_version}/xcaddy"

    @property
    def govulncheck(self):
        return f"{BUILD_ROOT}/tools/govulncheck-{self.govulncheck_version}/govulncheck"

    @property
    def caddy_bin(self):
        return (
            f"/usr/local/lib/caddy/caddy-{self.caddy_version}"
            f"-joker-{self.joker_rev[:7]}-go{self.go_version}"
        )


def layout(data) -> Layout:
    """Builds the layout from a host's data."""
    return Layout(
        go_version=data.go_version,
        go_sha256=data.go_sha256,
        xcaddy_version=data.xcaddy_version,
        govulncheck_version=data.govulncheck_version,
        caddy_version=data.caddy_version,
        joker_plugin=data.joker_plugin,
        joker_rev=data.joker_plugin_rev,
    )


def missing(path):
    """Returns an `_if` check that is true while `path` does not exist on the host."""
    return lambda: host.get_fact(File, path=path) is None
