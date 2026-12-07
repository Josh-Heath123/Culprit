# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""The dashboard's Caddy is built from its committed module graph (F44-093).

An outage of sum.golang.org failed main's push run 45425513632: every image
build fetched Caddy's modules through xcaddy and checked each against the
checksum database. As ruled at batch 3's review, the graph is committed in
frontend/caddy/ (generated once by xcaddy) and built with -mod=readonly, so a
missing go.sum entry fails the build instead of reaching out; Dependabot
keeps the directory current. The build itself runs in CI's image builds;
these hold the files to the ruling.
"""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
DOCKERFILE = ROOT / "frontend" / "Dockerfile"
GRAPH = ROOT / "frontend" / "caddy"


def _caddy_stage() -> str:
    text = DOCKERFILE.read_text(encoding="utf-8")
    match = re.search(r"^FROM golang:\S+ AS caddy\n(.*?)(?=^FROM )", text, re.M | re.S)
    assert match, "frontend/Dockerfile has no `FROM golang:... AS caddy` stage"
    return match.group(1)


def test_the_build_reads_the_committed_graph_read_only() -> None:
    stage = _caddy_stage()
    assert "xcaddy" not in stage, "the image build runs xcaddy, which resolves modules afresh"
    assert re.search(r"COPY caddy/go\.mod caddy/go\.sum caddy/main\.go", stage), stage
    build = re.search(r"go build (.*?) \.$", stage, re.S | re.M)
    assert build, stage
    flags = build.group(1)
    assert "-mod=readonly" in flags
    # xcaddy v0.4.7's own build flags, so the binary is built as it was.
    for flag in ('-ldflags "-w -s"', "-trimpath", "-tags nobadger,nomysql,nopgx"):
        assert flag in flags, f"{flag} is missing from the build"


def test_nothing_turns_the_checksum_database_or_the_read_only_build_off() -> None:
    stage = _caddy_stage()
    for setting in (
        "GOFLAGS=-mod=mod",
        "-mod=mod",
        "GONOSUMDB",
        "GONOSUMCHECK",
        "GOSUMDB=off",
        "GOINSECURE",
        "GOPRIVATE",
        "GOPROXY=direct",
    ):
        assert setting not in stage, f"the caddy stage sets {setting}"


CADDY = "github.com/caddyserver/caddy/v2"
# Caddy's own command and its standard modules, as xcaddy generated main.go:
# the ruled plugins are none beyond the standard set.
MAIN_IMPORTS = {"time/tzdata", f"{CADDY}/cmd", f"{CADDY}/modules/standard"}


def _semver(version: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", version)
    assert match, f"{version} is not a release version; read it by hand before pinning to it"
    return (int(match[1]), int(match[2]), int(match[3]))


def _required(go_mod: str) -> dict[str, str]:
    """Every module go.mod requires, at the version the graph selects."""
    required = dict(re.findall(r"^require (\S+) (\S+)$", go_mod, re.M))
    for block in re.findall(r"^require \(\n(.*?)^\)", go_mod, re.M | re.S):
        required.update(re.findall(r"^\t(\S+) (\S+)", block, re.M))
    return required


def test_the_graph_is_caddy_and_its_standard_modules() -> None:
    """Q51 (batch 5's review): the graph's shape, not a version.

    Caddy is whatever version go.mod requires, so Dependabot can move it;
    go.sum must hold that version, or the read-only build cannot run.
    """
    go_mod = (GRAPH / "go.mod").read_text(encoding="utf-8")
    assert re.search(r"^module caddy$", go_mod, re.M), go_mod
    version = _required(go_mod).get(CADDY)
    assert version, f"frontend/caddy/go.mod requires no {CADDY}"
    _semver(version)
    go_sum = (GRAPH / "go.sum").read_text(encoding="utf-8")
    for entry in (f"{CADDY} {version} h1:", f"{CADDY} {version}/go.mod h1:"):
        assert re.search(rf"^{re.escape(entry)}", go_sum, re.M), (
            f"go.sum has no `{entry}`: go.mod and go.sum disagree on Caddy's version"
        )
    main = (GRAPH / "main.go").read_text(encoding="utf-8")
    imports = set(re.findall(r'^\s*(?:\w+|_)?\s*"([^"]+)"$', main, re.M))
    assert imports == MAIN_IMPORTS, f"main.go imports {sorted(imports)}"
    assert "caddycmd.Main()" in main


def test_every_replace_raises_a_version_the_graph_would_choose() -> None:
    """Q51: a replace exists only to lift a module above what Caddy asks for.

    One at or below the graph's own choice is a pin to drop: left in, it would
    hold the module back once a later Caddy asks for more.
    """
    go_mod = (GRAPH / "go.mod").read_text(encoding="utf-8")
    required = _required(go_mod)
    replaces = re.findall(r"^replace (\S+) => (\S+) (\S+)$", go_mod, re.M)
    assert all(old == new for old, new, _ in replaces), f"a replace swaps a module: {replaces}"
    for module, _, pinned in replaces:
        chosen = required.get(module)
        assert chosen, f"{module} is replaced but nothing in the graph requires it"
        assert _semver(pinned) > _semver(chosen), (
            f"replace {module} => {pinned} does not raise the graph's own {chosen}: drop it"
        )


def test_dependabot_keeps_the_graph_current() -> None:
    config = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    entries = [
        update
        for update in config["updates"]
        if update["package-ecosystem"] == "gomod" and update["directory"] == "/frontend/caddy"
    ]
    assert len(entries) == 1, config["updates"]
    assert entries[0]["schedule"]["interval"] == "weekly"


def _final_stage() -> str:
    text = DOCKERFILE.read_text(encoding="utf-8")
    stages = re.split(r"^FROM ", text, flags=re.M)
    return "FROM " + stages[-1]


def test_caddy_runs_as_a_user_other_than_root() -> None:
    """F44-088: the frontend image ran Caddy as root.

    As the review of batch 4 ruled: a user other than root, keeping port 80
    (and 443) through a file capability set in the build stage, so no
    published port moves and the final stage installs no setcap.
    """
    final = _final_stage()
    users = re.findall(r"^USER\s+(\S+)", final, re.M)
    assert users, "the final stage never leaves root"
    assert users[-1] not in ("root", "0", "0:0"), f"the final stage runs as {users[-1]}"
    assert re.search(
        rf"chown\b.*\b{re.escape(users[-1].split(':')[0])}\b.*/data.*/config", final
    ), "Caddy's /data and /config are not the user's to write"
    assert "setcap" not in final and "libcap" not in final, "setcap belongs in the build stage only"
    stage = _caddy_stage()
    assert re.search(r"setcap cap_net_bind_service=\+ep /usr/bin/caddy", stage), (
        "the build stage does not give caddy the capability to bind port 80"
    )
