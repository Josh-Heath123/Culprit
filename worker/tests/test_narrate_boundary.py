# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""The narrator's two `lint-imports` contracts cover every package — Phase 35
part 2, standing invariant 9.

A forbidden contract checks only the source modules it names. A package
added to app/ tomorrow and not named would be free to import a provider
client, or to read a narration, with the contract still green. This fails
first: every module and package under app/ except app.narrate itself and
app.main (which only schedules the job) must be a source of both.
"""

import tomllib
from pathlib import Path

WORKER = Path(__file__).resolve().parent.parent
CONTRACTS = ("only the narrator talks to a provider", "nothing downstream reads a narration")
EXEMPT = {"app.narrate", "app.main"}


def _contract(name: str) -> dict:
    config = tomllib.loads((WORKER / "pyproject.toml").read_text(encoding="utf-8"))
    for contract in config["tool"]["importlinter"]["contracts"]:
        if contract["name"] == name:
            return contract
    raise AssertionError(f"no contract named {name!r}")


def _app_modules() -> set[str]:
    found = set()
    for path in (WORKER / "app").iterdir():
        if path.is_dir() and (path / "__init__.py").exists():
            found.add(f"app.{path.name}")
        elif path.suffix == ".py" and path.stem != "__init__":
            found.add(f"app.{path.stem}")
    return found - EXEMPT


def test_every_package_is_a_source_of_both_contracts() -> None:
    modules = _app_modules()
    assert "app.anomaly" in modules and "app.rag" in modules  # the walk found app/
    for name in CONTRACTS:
        sources = set(_contract(name)["source_modules"])
        missing = modules - sources
        assert not missing, f"{name}: {sorted(missing)} not named as a source"
        assert "culprit_model" in sources


def test_the_contracts_forbid_what_they_say() -> None:
    assert {"httpx", "anthropic"} <= set(_contract(CONTRACTS[0])["forbidden_modules"])
    assert _contract(CONTRACTS[1])["forbidden_modules"] == ["app.narrate"]


# F44-045: the paths around the provider contract. The standard library's
# clients and Google's SDK are forbidden like any other; Voyage is held to
# app.rag by a contract of its own; and app.main, which must import the jobs
# it schedules, may import no client itself.
CLIENTS = {
    "httpx", "anthropic", "openai", "ollama", "aiohttp", "requests", "urllib", "http", "google",
}


def test_the_provider_contract_names_the_standard_librarys_clients() -> None:
    forbidden = set(_contract(CONTRACTS[0])["forbidden_modules"])
    assert forbidden >= CLIENTS


def test_only_rag_reaches_voyage() -> None:
    # Every package but app.rag, which embeds, and app.main, which schedules
    # the embedding job and is held by a contract of its own. The narrator
    # too (F44-094): _app_modules() leaves it out for the two contracts
    # above, where it is the one exempt, but it is not exempt here.
    contract = _contract("only RAG reaches Voyage")
    assert contract["forbidden_modules"] == ["voyageai"]
    sources = set(contract["source_modules"])
    missing = ((_app_modules() | {"app.narrate"}) - {"app.rag"}) - sources
    assert not missing, f"{sorted(missing)} not named as a source"
    assert "app.rag" not in sources and "app.main" not in sources and "culprit_model" in sources


def test_app_main_imports_no_client_itself() -> None:
    contract = _contract("app.main schedules and imports no client")
    assert contract["source_modules"] == ["app.main"]
    assert contract.get("allow_indirect_imports") is True
    assert CLIENTS | {"voyageai"} <= set(contract["forbidden_modules"])
