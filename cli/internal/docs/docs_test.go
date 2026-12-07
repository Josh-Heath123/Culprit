// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

package docs

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// Every link names a document that exists in this repository's docs/, so
// a renamed document fails here before a user follows a dead link.
func TestEveryLinkNamesADocumentThatExists(t *testing.T) {
	for _, link := range []string{Manifest, Guide, Install, Limits, Permissions, Probes, ExtractorProtocol} {
		name, ok := strings.CutPrefix(link, Base)
		if !ok || strings.Contains(name, "/") {
			t.Errorf("%s is not a document under %s", link, Base)
			continue
		}
		if _, err := os.Stat(filepath.Join("..", "..", "..", "docs", name)); err != nil {
			t.Errorf("%s names docs/%s, which does not exist: %v", link, name, err)
		}
	}
}
