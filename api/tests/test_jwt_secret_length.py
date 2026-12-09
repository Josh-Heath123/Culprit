# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""The API refuses to start with a JWT_SECRET_KEY shorter than 32 bytes (F44-086).

HS256 needs a key of at least 256 bits (RFC 7518, section 3.2). Nothing
refused a short one, so `api/.env.example`'s placeholder, a value anyone can
read, signed sessions as readily as a generated key. The rule is the key's
length, never a list of known placeholders. As the review of batch 4 ruled,
the keys this repository's own CI and tests start the API with are checked
first: a rule that refused them would turn every run red.
"""

import importlib
import pathlib
import re

import pytest
from app.env import MissingConfigError

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLACEHOLDER = "change-me-jwt-secret-key"

#: Where this repository starts the API, or imports it, with a key of its own.
STARTS_THE_API = [
    ".github/workflows/ci-cd.yml",
    ".github/workflows/images.yml",
    "justfile",
    "api/tests/conftest.py",
]


def _keys_in(relative: str) -> list[str]:
    text = (ROOT / relative).read_text(encoding="utf-8")
    return re.findall(r"""JWT_SECRET_KEY["']?\s*[:=]\s*["']?([A-Za-z0-9_.-]+)""", text)


def test_every_key_this_repository_starts_the_api_with_is_long_enough() -> None:
    found = {relative: _keys_in(relative) for relative in STARTS_THE_API}
    assert all(found.values()), f"a file named here no longer sets a key: {found}"
    short = [
        f"{where}: {len(key)} bytes"
        for where, keys in found.items()
        for key in keys
        if len(key.encode()) < 32
    ]
    assert not short, f"CI or the tests would start the API with a short key: {short}"


def _reload_with(monkeypatch: pytest.MonkeyPatch, key: str):
    import app.auth.config as config

    monkeypatch.setenv("JWT_SECRET_KEY", key)
    return importlib.reload(config)


@pytest.fixture
def restore_config(monkeypatch: pytest.MonkeyPatch):
    yield
    monkeypatch.undo()
    import app.auth.config as config

    importlib.reload(config)


def test_the_example_placeholder_is_refused(monkeypatch, restore_config) -> None:
    with pytest.raises(MissingConfigError) as refused:
        _reload_with(monkeypatch, PLACEHOLDER)
    message = str(refused.value)
    assert "JWT_SECRET_KEY" in message and "24 bytes" in message and "32" in message, message
    assert PLACEHOLDER not in message, "the refusal repeated the key it refused"


def test_thirty_one_bytes_is_refused_and_thirty_two_is_not(monkeypatch, restore_config) -> None:
    with pytest.raises(MissingConfigError):
        _reload_with(monkeypatch, "k" * 31)
    assert _reload_with(monkeypatch, "k" * 32).JWT_SECRET_KEY == "k" * 32


def test_the_rule_counts_utf8_bytes_not_characters(monkeypatch, restore_config) -> None:
    # F44-130: RFC 7518 counts bits, so the rule counts UTF-8 bytes. Sixteen
    # two-byte characters are 32 bytes, and accepted; a rule counting
    # characters would see 16 and refuse them. Thirty-one bytes, here in 16
    # characters, are refused, and the refusal counts them in bytes.
    sixteen_two_byte = "é" * 16
    assert len(sixteen_two_byte) == 16 and len(sixteen_two_byte.encode("utf-8")) == 32
    assert sixteen_two_byte == _reload_with(monkeypatch, sixteen_two_byte).JWT_SECRET_KEY

    thirty_one_bytes = "é" * 15 + "k"
    assert len(thirty_one_bytes.encode("utf-8")) == 31
    with pytest.raises(MissingConfigError) as refused:
        _reload_with(monkeypatch, thirty_one_bytes)
    assert "31 bytes" in str(refused.value), str(refused.value)


def test_both_example_files_hold_the_placeholder_the_rule_refuses() -> None:
    for example in ("api/.env.example", "infra/.env.prod.example"):
        assert f"JWT_SECRET_KEY={PLACEHOLDER}" in (ROOT / example).read_text(encoding="utf-8"), (
            example
        )
