# Loota reverse proxy

Caddy runs on Loota (Linux Mint, amd64) as a systemd service, serves a simple service index page at
`loota.tiuhti.net`, and proxies `<app>.loota.tiuhti.net` to apps (including Cockpit) that listen on
plain HTTP on localhost. Caddy gets certificates for `loota.tiuhti.net` and `*.loota.tiuhti.net`
from Let's Encrypt through a DNS-01 challenge against Joker's Dynamic DNS API. The names resolve
only in the LAN (UniFi DNS). Certificate Transparency logs show only `loota.tiuhti.net` and the
wildcard name, so the app names stay private.

[pyinfra](https://docs.pyinfra.com/en/3.x/) does the whole setup from the Mac: it builds Caddy on
Loota, installs it and the configuration, and restarts or reloads the service when something
changed.

## Files

- deploy.py calls the deploy stages in order. Each stage is a module under tasks/, and pyinfra
  prints its operations under the stage's name:
  - tasks/caddy_user.py creates the `caddy` user and installs caddy.env and the systemd unit.
  - tasks/toolchain.py installs Go, xcaddy and govulncheck.
  - tasks/caddy_build.py builds Caddy with the Joker plugin and runs govulncheck on it.
  - tasks/caddy_config.py renders the index page, validates the new binary and Caddyfile, then puts
    both live.
  - tasks/service.py restarts or reloads Caddy.
  - tasks/cockpit.py installs /etc/cockpit/cockpit.conf and binds cockpit.socket to loopback only.
  - tasks/firewall.py opens the ports configured in group_data/all.py in ufw.
  - tasks/layout.py derives the paths on Loota from the pinned versions.

  pyinfra imports tasks/ from the current directory, so run it from this directory.
- inventory.py names the host and the SSH user (`kimmo`). The SSH port and key come from
  ~/.ssh/config.
- group_data/all.py holds the domain, the app list, the firewall rules and the pinned versions.
- templates/Caddyfile.j2 renders /etc/caddy/Caddyfile from the domain and app list.
- templates/index.html.j2 renders /var/www/loota/index.html listing the indexed services at
  https://loota.tiuhti.net.
- templates/cockpit.conf.j2 renders /etc/cockpit/cockpit.conf so Cockpit accepts proxied requests
  from Caddy over localhost.
- templates/cockpit-listen.conf.j2 renders /etc/systemd/system/cockpit.socket.d/listen.conf to
  bind cockpit.socket strictly to loopback (127.0.0.1 and ::1).
- templates/caddy.service.j2 renders /etc/systemd/system/caddy.service (enabling `ProtectHome=tmpfs`
  with `BindReadOnlyPaths` when any static app lives under `/home`, `/root` or `/run/user`).
- caddy.env.example is the template for caddy.env, which holds the Joker credentials and is
  gitignored.

## Apps

Apps are listed in group_data/all.py:

```python
apps = {
    "mine-valley": {
        "port": 3000,
        "paths": {
            "/polku": 4777,
            "/shadow": 9630,
        },
    },
    "roboland": {
        "port": 3100,
        "paths": {
            "/polku": 4877,
            "/shadow": 9730,
        },
    },
    "monster-boss": {
        "port": 3200,
        "paths": {
            "/polku": 4977,
            "/shadow": 9830,
        },
    },
}
```

Each entry becomes `<name>.loota.tiuhti.net` → `localhost:<port>`. Any other name under
`loota.tiuhti.net` is aborted. To add an app, add an entry and an alias record in UniFi, then
deploy. The wildcard certificate already covers the new name.

An entry is either a port (`"name": 3000`), a dict with `port` and optional `paths`, or a dict with
`root` to serve static files directly with `file_server` (for example
`"cubinion": {"root": "/home/kimmo/projects/cubinion"}`). Any dict entry can also set `"index": False`
to omit the app from the index page at `https://loota.tiuhti.net`. When a `root` points inside
`/home`, `/root` or `/run/user`, `caddy.service` switches to `ProtectHome=tmpfs` with a
`BindReadOnlyPaths=-<root>` entry so only that directory is exposed read-only to Caddy; the
directory and files should be readable by the `caddy` user (e.g. `o+rX`, default `0755`/`0644`).
Each path prefix is proxied to its own localhost port with the prefix
removed, so `/polku/sessions` reaches `localhost:4777/sessions`. Every other path goes to `port`.
The app itself can no longer serve anything under those prefixes.

The clients of the extra servers must be given the prefixed URL:

- Polku: `init` with `:endpoint "https://mine-valley.loota.tiuhti.net/polku"`, and
  `polku serve --origin https://mine-valley.loota.tiuhti.net` (or `POLKU_ORIGIN`). Without the
  origin, Polku answers POST requests with 403.
- shadow-cljs: `:devtools {:devtools-url "https://mine-valley.loota.tiuhti.net/shadow"}` in the
  build. The client then opens its websocket to `wss://mine-valley.loota.tiuhti.net/shadow/api/remote-relay`.

## Cockpit

`https://cockpit.loota.tiuhti.net` proxies to Cockpit on `localhost:9090` (`"cockpit": 9090` in
`apps`), so port 9090 does not need to be opened in ufw. `tasks/cockpit.py` writes:

- `/etc/cockpit/cockpit.conf` with `Origins` for `cockpit.loota.tiuhti.net`,
  `ProtocolHeader = X-Forwarded-Proto`, `ForwardedForHeader = X-Forwarded-For` and
  `AllowUnencrypted = true`,
- `/etc/systemd/system/cockpit.socket.d/listen.conf` binding `cockpit.socket` strictly to
  `127.0.0.1:9090` and `[::1]:9090` so external clients cannot bypass Caddy or spoof forwarded
  headers even if ufw is off,

and restarts `cockpit.socket` / `cockpit.service` when active and changed.

## Firewall

Inbound ufw rules are listed in group_data/all.py:

```python
firewall_rules = {
    "caddy": {"ports": [80, 443], "proto": "tcp"},
}
```

Each key names the rule and is saved as its ufw comment. An entry is a port (`9090`), a list of
ports (`[80, 443]`), a port range (`"6000:6010"`), or a dict with `port` or `ports`, optional
`proto` (`"tcp"` by default, or `"udp"` / `"any"`), and optional `action` (`"allow"` by default,
or `"limit"`, `"deny"`, `"reject"`). Multiport and range rules require `"tcp"` or `"udp"`.

If ufw is installed, the deploy adds any configured rule that `ufw show added` does not list yet.
Removing an entry from `firewall_rules` does not delete the existing rule from ufw; remove it by
hand with `sudo ufw delete ...` if needed.

## Prerequisites

On the Mac only [uv](https://docs.astral.sh/uv/) is needed. `uv run` installs the pyinfra version
pinned in pyproject.toml into `.venv`.

`ssh kimmo@loota.tiuhti.net` must work with a key, and `kimmo` needs sudo rights on Loota.
Sudo on Loota answers in Finnish (`sudo: vaaditaan salasana`), and pyinfra does not recognise
that wording as a password prompt. The deploy command therefore passes `--use-sudo-password`,
which makes pyinfra ask for the password up front.

Ports 80 and 443 must be free on Loota. If ufw is installed, the deploy adds the rules configured
in `firewall_rules` (ports 80 and 443 for Caddy). Without those rules, ufw drops the packets and
requests time out.

## Joker

In the Joker DNS settings for tiuhti.net, enable Dynamic DNS. Joker shows a Dynamic DNS username
and password, which differ from the account login. Caddy creates and removes the
`_acme-challenge.loota.tiuhti.net` TXT records itself.

Copy caddy.env.example to caddy.env and fill in `JOKER_USERNAME`, `JOKER_PASSWORD` and
`ACME_EMAIL`. The deploy refuses to start without caddy.env.

For the first deploy, uncomment `ACME_CA` to use Let's Encrypt staging. A failed setup then does
not use up the production rate limits. Staging certificates are not trusted, so `curl -k` is
needed while testing. When staging works, comment the line out again and deploy. The changed
caddy.env restarts Caddy, which then requests a production certificate.

## DNS (UniFi, by hand)

In Policy Table → DNS:

- Host record `loota.tiuhti.net` → Loota's IP
- Alias record `mine-valley.loota.tiuhti.net` → `loota.tiuhti.net`
- Alias record `roboland.loota.tiuhti.net` → `loota.tiuhti.net`
- Alias record `monster-boss.loota.tiuhti.net` → `loota.tiuhti.net`
- Alias record `witch-maker.loota.tiuhti.net` → `loota.tiuhti.net`
- Alias record `christmas-gnomes.loota.tiuhti.net` → `loota.tiuhti.net`
- Alias record `cockpit.loota.tiuhti.net` → `loota.tiuhti.net`
- Alias record `cubinion.loota.tiuhti.net` → `loota.tiuhti.net`

## Deploy

```sh
uv run pyinfra inventory.py deploy.py --use-sudo-password
```

Add `--dry` to see what would change without changing anything.

The deploy is idempotent. In order, it:

1. creates the `caddy` system user (home /var/lib/caddy), /etc/caddy, /etc/caddy/caddy.env
   (`root:caddy`, mode 0600) and the systemd unit,
2. downloads the pinned Go toolchain into /opt/caddy-build (checking its SHA-256), and installs
   xcaddy and govulncheck there,
3. builds Caddy with the Joker plugin as
   /usr/local/lib/caddy/caddy-<caddy version>-joker-<plugin commit>-go<go version>, unless that
   file already exists, and checks that it contains `dns.providers.joker`,
4. runs govulncheck on a new binary. It prints the summary line and writes the full report next
   to the binary. Findings do not fail the deploy.
5. installs `/var/www/loota/index.html`, renders the Caddyfile to /etc/caddy/Caddyfile.new and
   runs `caddy validate` on it with the new binary, as the `caddy` user with caddy.env loaded,
6. points /usr/local/bin/caddy at the new binary and installs the Caddyfile,
7. restarts Caddy if the binary, the unit or caddy.env changed. Otherwise it reloads Caddy if the
   Caddyfile changed.
8. installs `/etc/cockpit/cockpit.conf` and `/etc/systemd/system/cockpit.socket.d/listen.conf`
   (loopback-only bind) and restarts `cockpit.socket` / `cockpit.service` if active,
9. adds each ufw rule from `firewall_rules` in group_data/all.py if ufw is installed and
   `ufw show added` does not list that rule yet.

If validation fails, the deploy stops at step 5. The live binary, the Caddyfile and the running
service stay as they were.

After the first deploy:

```sh
curl https://mine-valley.loota.tiuhti.net
ssh loota journalctl -u caddy -f
```

## Upgrading

Change the versions in group_data/all.py and deploy. A new Caddy, plugin or Go version produces
a new binary file name, so the next deploy builds it, validates it and switches
/usr/local/bin/caddy to it. Old binaries stay in /usr/local/lib/caddy until removed by hand.

The plugin is built against Caddy v2.10.2. Upgrade `caddy_version` only after checking that the
plugin supports the new version. The plugin is pinned to a commit on its `main` branch, because
the latest tag (v0.0.5) predates the move of the DNS code into libdns-joker.

For a new Go version, take the SHA-256 of the linux-amd64 tarball from
https://go.dev/dl/?mode=json&include=all.
