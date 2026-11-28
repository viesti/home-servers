"""Builds Caddy with the Joker DNS plugin and scans the new binary with govulncheck."""

from pyinfra import logger
from pyinfra.api import deploy
from pyinfra.operations import python, server

from tasks.layout import BUILD_ROOT, Layout, missing


@deploy("Caddy build")
def caddy_build(lay: Layout):
    """Builds the binary unless a file for this version combination already exists."""
    build = server.shell(
        name=f"Build Caddy {lay.caddy_version} with the Joker plugin",
        commands=[
            f"cd {BUILD_ROOT} && {lay.xcaddy} build {lay.caddy_version}"
            f" --with {lay.joker_plugin}@{lay.joker_rev} --output {lay.caddy_bin}.tmp",
            f"{lay.caddy_bin}.tmp list-modules | grep -qx dns.providers.joker",
            f"mv {lay.caddy_bin}.tmp {lay.caddy_bin}",
        ],
        _env=lay.go_env,
        _if=missing(lay.caddy_bin),
    )

    # govulncheck exits non-zero when it finds anything; findings are reported, not fatal
    vulns = server.shell(
        name="govulncheck on the Caddy binary",
        commands=[
            f"{lay.govulncheck} -mode=binary {lay.caddy_bin} > {lay.caddy_bin}.govulncheck.txt;"
            f" grep -E '^(Your code is affected|No vulnerabilities found)' {lay.caddy_bin}.govulncheck.txt"
        ],
        _env=lay.go_env,
        _if=build.did_change,
    )

    def report_vulns():
        logger.warning(f"govulncheck: {vulns.stdout} Full report in {lay.caddy_bin}.govulncheck.txt")

    python.call(name="Report govulncheck summary", function=report_vulns, _if=vulns.did_change)
