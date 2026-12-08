# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Every published port is on 127.0.0.1, unless it is meant to be reached
from elsewhere (F44-085).

`just up` published Postgres, Redis, Grafana and Tempo on every interface,
with the development credentials everyone has, so anyone on the same network
could reach them. A port published as "5432:5432" listens on 0.0.0.0. Each
published port of each compose file names 127.0.0.1, or is listed below with
the reason it must be reachable from elsewhere.
"""

import re

import pytest
import yaml
from test_compose_logging import NOT_RUN, ROOT, compose_files

#: (file, service): why it is published beyond this machine.
REACHABLE = {
    ("infra/docker-compose.prod.yml", "frontend"): (
        "the public dashboard and API, on 80 and 443, behind TLS"
    ),
    ("infra/docker-compose.quickstart.yml", "frontend"): (
        "the agent's containers reach the quickstart's control plane at host.docker.internal, "
        "the Docker bridge's gateway, where a port bound to 127.0.0.1 does not answer"
    ),
}


def published(service: dict) -> list[str]:
    """Each published port's host address: '' when it names none (every interface)."""
    hosts = []
    for port in service.get("ports") or []:
        if isinstance(port, dict):
            hosts.append(str(port.get("host_ip", "")))
            continue
        # [HOST_IP:]HOST_PORT:CONTAINER_PORT, where either port may be ${VAR...}.
        parts = re.findall(r"\$\{[^}]*\}|[^:]+", str(port))
        hosts.append(parts[0] if len(parts) == 3 else "")
    return hosts


def test_the_reader_knows_both_forms() -> None:
    service = {
        "ports": [
            "5432:5432",
            "127.0.0.1:${PORT:-80}:80",
            "${P}:3000",
            {"target": 1, "host_ip": "127.0.0.1"},
        ]
    }
    assert published(service) == ["", "127.0.0.1", "", "127.0.0.1"]


@pytest.mark.parametrize("relative", [f for f in compose_files() if f not in NOT_RUN])
def test_every_published_port_is_on_loopback(relative: str) -> None:
    services = (yaml.safe_load((ROOT / relative).read_text(encoding="utf-8")) or {}).get(
        "services"
    ) or {}
    open_ports = [
        f"{name}: {host or 'every interface'}"
        for name, service in services.items()
        if (relative, name) not in REACHABLE
        for host in published(service or {})
        if host != "127.0.0.1"
    ]
    assert not open_ports, f"{relative} publishes beyond this machine:\n" + "\n".join(open_ports)


def test_every_exception_still_exists() -> None:
    for relative, name in REACHABLE:
        services = yaml.safe_load((ROOT / relative).read_text(encoding="utf-8"))["services"]
        assert published(services[name]), (
            f"{relative} {name} no longer publishes a port: drop it here"
        )
