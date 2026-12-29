domain = "loota.tiuhti.net"

# Subdomain of `domain` mapped to either the localhost port the app listens on
# or a static file directory (`"root"`). A dict entry with `"port"` also maps
# path prefixes to other ports (Caddy strips the prefix). Any dict entry can
# set `"index": False` to omit the app from the index page at `domain`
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
    "witch-maker": {
        "port": 3300,
        "paths": {
            "/polku": 5077,
            "/shadow": 9930,
        },
    },
    "christmas-gnomes": {
        "port": 3400,
        "paths": {
            "/polku": 5177,
            "/shadow": 10030,
        },
    },
    "cockpit": 9090,
    "cubinion": {"root": "/home/kimmo/projects/cubinion"},
}

# Inbound ufw rules keyed by name (also saved as the ufw rule comment). An entry
# is a port, a list of ports, or a dict with `port` or `ports`, optional `proto`
# (default "tcp"), and optional `action` (default "allow")
firewall_rules = {
    "caddy": {"ports": [80, 443], "proto": "tcp"},
}

# The Joker plugin is built against this Caddy version; upgrade only after
# checking the plugin supports the new one
caddy_version = "v2.10.2"

# A commit on main after v0.0.5; the tag predates the split into libdns-joker
joker_plugin = "github.com/samliddicott/caddy-dns-joker"
joker_plugin_rev = "267d0ad7f86148d43c22d56948ae45dfcdf7235c"

go_version = "1.26.11"
go_sha256 = "9849f4e04ee35303714e34fbc3ac8ab44ea3e448a95aa182f91e3b9b79c710ec"

xcaddy_version = "v0.4.5"
govulncheck_version = "v1.9.0"
