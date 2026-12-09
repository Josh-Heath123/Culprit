# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""F44-131: an absolute extract root is refused when the manifest is read,
saying a root is relative to culprit.yaml. The shared corpus holds both
readers to the same cases; this holds the API's message."""

import pytest
from app.model.manifest import ManifestError, load_manifest


def _manifest(root: str) -> str:
    return (
        "version: 1\ncomponents:\n  - name: shop\n    kind: service\n"
        "extract:\n  extractors:\n    - name: python\n      command: [culprit-extract-python]\n"
        f"  components:\n    shop: {{root: {root}, extractors: [python]}}\n"
    )


@pytest.mark.parametrize("root", ["/srv/shop", "'C:/srv/shop'", "'c:\srv'", "'\srv\shop'"])
def test_an_absolute_root_is_refused_saying_roots_are_relative(root: str) -> None:
    with pytest.raises(ManifestError) as refused:
        load_manifest(_manifest(root))
    message = str(refused.value)
    assert "extract.components.shop.root" in message, message
    assert "relative to the directory culprit.yaml is in" in message, message


def test_a_relative_root_is_read() -> None:
    extract = load_manifest(_manifest("srv/shop")).extract
    assert extract is not None
    assert extract.components["shop"].root == "srv/shop"
