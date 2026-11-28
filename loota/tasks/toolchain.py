"""Installs the pinned Go toolchain, xcaddy and govulncheck under the build root."""

import os

from pyinfra.api import deploy
from pyinfra.operations import files, server

from tasks.layout import BUILD_ROOT, Layout, missing


@deploy("Go toolchain")
def toolchain(lay: Layout):
    """Downloads and extracts Go, then installs xcaddy and govulncheck with it."""
    for path in (BUILD_ROOT, f"{BUILD_ROOT}/tools", "/usr/local/lib/caddy"):
        files.directory(name=path, path=path, mode="0755")

    files.download(
        name=f"Go {lay.go_version} tarball",
        src=f"https://go.dev/dl/go{lay.go_version}.linux-amd64.tar.gz",
        dest=lay.go_tarball,
        sha256sum=lay.go_sha256,
    )

    server.shell(
        name=f"Extract Go {lay.go_version}",
        commands=[
            f"mkdir -p {lay.go_root}.tmp",
            f"tar -xzf {lay.go_tarball} -C {lay.go_root}.tmp --strip-components=1",
            f"mv {lay.go_root}.tmp {lay.go_root}",
        ],
        _if=missing(f"{lay.go_root}/bin/go"),
    )

    for tool, module, version in (
        (lay.xcaddy, "github.com/caddyserver/xcaddy/cmd/xcaddy", lay.xcaddy_version),
        (lay.govulncheck, "golang.org/x/vuln/cmd/govulncheck", lay.govulncheck_version),
    ):
        server.shell(
            name=f"Install {os.path.basename(tool)} {version}",
            commands=[f"go install {module}@{version}"],
            _env={**lay.go_env, "GOBIN": os.path.dirname(tool)},
            _if=missing(tool),
        )
