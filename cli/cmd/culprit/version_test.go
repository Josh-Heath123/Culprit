// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

package main

import (
	"runtime/debug"
	"strings"
	"testing"
)

// F44-069: every local build said "culprit version 0.1.0", and a bug report
// could not say which commit it came from. --version names the commit and
// whether the tree it was built from was clean, from Go's build information,
// and says so when the build had none.
func TestTheVersionSaysWhichCommit(t *testing.T) {
	code, out, errOut := exitOf(t, "--version")
	if code != exitOK {
		t.Fatalf("--version exit %d: %s", code, errOut)
	}
	if !strings.Contains(out, "commit ") {
		t.Errorf("--version does not say which commit it was built from: %q", out)
	}
}

func TestDescribeVersion(t *testing.T) {
	revision := debug.BuildSetting{Key: "vcs.revision", Value: "665bd2e3d37ba00065392c804a6f6e263e23b882"}
	for _, c := range []struct {
		settings []debug.BuildSetting
		want     string
	}{
		{[]debug.BuildSetting{revision, {Key: "vcs.modified", Value: "false"}}, "0.1.0 (commit 665bd2e3d37b, clean tree)"},
		{[]debug.BuildSetting{revision, {Key: "vcs.modified", Value: "true"}}, "0.1.0 (commit 665bd2e3d37b, uncommitted changes)"},
		{nil, "0.1.0 (commit unknown: built without version control information)"},
	} {
		if got := describeVersion("0.1.0", c.settings); got != c.want {
			t.Errorf("describeVersion(%v) = %q, want %q", c.settings, got, c.want)
		}
	}
}
