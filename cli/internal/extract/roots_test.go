// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

package extract

import (
	"path/filepath"
	"strings"
	"testing"
)

// F44-131: an absolute extract root is refused when the manifest is read,
// saying a root is relative to culprit.yaml, instead of being joined to the
// manifest's directory. The corpus (shared/tests/manifest_corpus.json) holds
// the API to the same cases; this holds the message and the relative case.
func rootManifest(root string) string {
	return "version: 1\ncomponents:\n  - name: shop\n    kind: service\n" +
		"extract:\n  extractors:\n    - name: python\n      command: [culprit-extract-python]\n" +
		"  components:\n    shop: {root: " + root + ", extractors: [python]}\n"
}

func TestAnAbsoluteRootIsRefusedSayingRootsAreRelative(t *testing.T) {
	for _, root := range []string{"/srv/shop", "'C:/srv/shop'", `'c:\srv'`, `'\srv\shop'`} {
		_, err := LoadManifest(writeManifest(t, rootManifest(root)))
		if err == nil {
			t.Errorf("root %s: loaded, want refused", root)
			continue
		}
		if !strings.Contains(err.Error(), "extract.components.shop.root") ||
			!strings.Contains(err.Error(), "relative to the directory culprit.yaml is in") {
			t.Errorf("root %s: %v", root, err)
		}
	}
}

func TestARelativeRootIsJoinedToTheManifestsDirectory(t *testing.T) {
	path := writeManifest(t, rootManifest("srv/shop"))
	manifest, err := LoadManifest(path)
	if err != nil {
		t.Fatal(err)
	}
	targets := manifest.Targets(filepath.Dir(path))
	want := filepath.Join(filepath.Dir(path), "srv", "shop")
	if len(targets) != 1 || targets[0].Root != want {
		t.Fatalf("targets %+v, want one rooted at %s", targets, want)
	}
}
