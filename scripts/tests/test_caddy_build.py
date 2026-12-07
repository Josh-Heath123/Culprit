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
    build = re.search(r"go build (.*?)\.\s*$", stage, re.S)
    assert build, stage
    flags = build.group(1)
    assert "-mod=readonly" in flags
    # xcaddy v0.4.7's own build flags, so the binary is built as it was.
    for flag in ('-ldflags "-w -s"', "-trimpath", "-tags nobadger,nomysql,nopgx"):
        assert flag in flags, f"{flag} is missing from the build"


def test_nothing_turns_the_checksum_database_or_the_read_only_build_off() -> None:
    stage = _caddy_stage()
    for setting in ("GOFLAGS=-mod=mod", "-mod=mod", "GONOSUMDB", "GONOSUMCHECK", "GOSUMDB=off",
                    "GOINSECURE", "GOPRIVATE", "GOPROXY=direct"):
        assert setting not in stage, f"the caddy stage sets {setting}"


def test_the_graph_is_caddy_with_the_ruled_pins() -> None:
    go_mod = (GRAPH / "go.mod").read_text(encoding="utf-8")
    assert re.search(r"^require github\.com/caddyserver/caddy/v2 v2\.11\.7$", go_mod, re.M)
    assert re.search(r"^replace golang\.org/x/net => golang\.org/x/net v0\.62\.0$", go_mod, re.M)
    assert re.search(
        r"^replace github\.com/go-jose/go-jose/v4 => github\.com/go-jose/go-jose/v4 v4\.1\.6$",
        go_mod,
        re.M,
    )
    go_sum = (GRAPH / "go.sum").read_text(encoding="utf-8")
    assert re.search(r"^github\.com/caddyserver/caddy/v2 v2\.11\.7 h1:", go_sum, re.M)
    assert "caddycmd.Main()" in (GRAPH / "main.go").read_text(encoding="utf-8")


def test_dependabot_keeps_the_graph_current() -> None:
    config = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    entries = [
        update
        for update in config["updates"]
        if update["package-ecosystem"] == "gomod" and update["directory"] == "/frontend/caddy"
    ]
    assert len(entries) == 1, config["updates"]
    assert entries[0]["schedule"]["interval"] == "weekly"
