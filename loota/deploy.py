"""Builds Caddy with the Joker DNS plugin on Loota and runs it as a systemd service."""

import os

from pyinfra import config, host, logger
from pyinfra.facts.files import File
from pyinfra.facts.server import Command, Which
from pyinfra.operations import files, python, server, systemd
from pyinfra.operations.util import any_changed

config.SUDO = True

data = host.data
here = os.path.dirname(__file__)
env_file = os.path.join(here, "caddy.env")
if not os.path.exists(env_file):
    raise SystemExit(f"{env_file} is missing; copy caddy.env.example and fill it in")

build_root = "/opt/caddy-build"
go_root = f"{build_root}/go{data.go_version}"
go_tarball = f"{build_root}/go{data.go_version}.linux-amd64.tar.gz"
xcaddy = f"{build_root}/tools/xcaddy-{data.xcaddy_version}/xcaddy"
govulncheck = f"{build_root}/tools/govulncheck-{data.govulncheck_version}/govulncheck"
caddy_bin = (
    f"/usr/local/lib/caddy/caddy-{data.caddy_version}"
    f"-joker-{data.joker_plugin_rev[:7]}-go{data.go_version}"
)
caddyfile = "/etc/caddy/Caddyfile"

go_env = {
    "PATH": f"{go_root}/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
    "GOPATH": f"{build_root}/gopath",
    "GOCACHE": f"{build_root}/cache",
    "GOTOOLCHAIN": "local",
    "CGO_ENABLED": "0",
}


def missing(path):
    """Returns an `_if` check that is true while `path` does not exist on the host."""
    return lambda: host.get_fact(File, path=path) is None


# The caddy user and the files it reads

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
    name="Joker credentials in /etc/caddy/caddy.env",
    src=env_file,
    dest="/etc/caddy/caddy.env",
    user="root",
    group="caddy",
    mode="0600",
)

unit = files.put(
    name="systemd unit",
    src=os.path.join(here, "files/caddy.service"),
    dest="/etc/systemd/system/caddy.service",
    mode="0644",
)


# Build toolchain, pinned and kept under build_root

for path in (build_root, f"{build_root}/tools", "/usr/local/lib/caddy"):
    files.directory(name=path, path=path, mode="0755")

files.download(
    name=f"Go {data.go_version} tarball",
    src=f"https://go.dev/dl/go{data.go_version}.linux-amd64.tar.gz",
    dest=go_tarball,
    sha256sum=data.go_sha256,
)

server.shell(
    name=f"Extract Go {data.go_version}",
    commands=[
        f"mkdir -p {go_root}.tmp",
        f"tar -xzf {go_tarball} -C {go_root}.tmp --strip-components=1",
        f"mv {go_root}.tmp {go_root}",
    ],
    _if=missing(f"{go_root}/bin/go"),
)

for tool, module, version in (
    (xcaddy, "github.com/caddyserver/xcaddy/cmd/xcaddy", data.xcaddy_version),
    (govulncheck, "golang.org/x/vuln/cmd/govulncheck", data.govulncheck_version),
):
    server.shell(
        name=f"Install {os.path.basename(tool)} {version}",
        commands=[f"go install {module}@{version}"],
        _env={**go_env, "GOBIN": os.path.dirname(tool)},
        _if=missing(tool),
    )


# Caddy binary; each version combination gets its own file

build = server.shell(
    name=f"Build Caddy {data.caddy_version} with the Joker plugin",
    commands=[
        f"cd {build_root} && {xcaddy} build {data.caddy_version}"
        f" --with {data.joker_plugin}@{data.joker_plugin_rev} --output {caddy_bin}.tmp",
        f"{caddy_bin}.tmp list-modules | grep -qx dns.providers.joker",
        f"mv {caddy_bin}.tmp {caddy_bin}",
    ],
    _env=go_env,
    _if=missing(caddy_bin),
)

# govulncheck exits non-zero when it finds anything; findings are reported, not fatal
vulns = server.shell(
    name="govulncheck on the Caddy binary",
    commands=[
        f"{govulncheck} -mode=binary {caddy_bin} > {caddy_bin}.govulncheck.txt;"
        f" grep -E '^(Your code is affected|No vulnerabilities found)' {caddy_bin}.govulncheck.txt"
    ],
    _env=go_env,
    _if=build.did_change,
)


def report_vulns():
    logger.warning(f"govulncheck: {vulns.stdout} Full report in {caddy_bin}.govulncheck.txt")


python.call(name="Report govulncheck summary", function=report_vulns, _if=vulns.did_change)


# Validate the candidate binary and Caddyfile before either goes live. A failed
# validation fails the host, so none of the operations below run

files.template(
    name="Candidate Caddyfile",
    src=os.path.join(here, "templates/Caddyfile.j2"),
    dest=f"{caddyfile}.new",
    mode="0644",
)

validate_cmd = (
    "cd /var/lib/caddy && set -a && . /etc/caddy/caddy.env && set +a && "
    f"exec runuser -u caddy -- env HOME=/var/lib/caddy {caddy_bin} validate"
    f" --config {caddyfile}.new --adapter caddyfile"
)
server.shell(
    name="caddy validate",
    commands=[validate_cmd],
)

binary = files.link(name="/usr/local/bin/caddy", path="/usr/local/bin/caddy", target=caddy_bin)

conf = files.template(
    name="Caddyfile",
    src=os.path.join(here, "templates/Caddyfile.j2"),
    dest=caddyfile,
    mode="0644",
)


# Service

systemd.daemon_reload(name="systemd daemon-reload", _if=unit.did_change)

restart = any_changed(binary, unit, env)

systemd.service(
    name="Restart caddy",
    service="caddy",
    restarted=True,
    _if=restart,
)

systemd.service(
    name="Reload caddy",
    service="caddy",
    reloaded=True,
    _if=[conf.did_change, lambda: not restart()],
)

systemd.service(name="caddy enabled and running", service="caddy", running=True, enabled=True)


# Firewall. ufw drops everything it has no rule for, which makes HTTPS time out

https_rule = "ufw allow 80,443/tcp"

server.shell(
    name="ufw allows HTTP and HTTPS",
    commands=[https_rule],
    _if=lambda: (
        host.get_fact(Which, command="ufw") is not None
        and https_rule not in host.get_fact(Command, command="ufw show added")
    ),
)
