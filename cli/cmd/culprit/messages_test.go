// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

package main

import (
	"go/ast"
	"go/parser"
	"go/token"
	"io/fs"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"testing"
)

// Where errors send people (Phase 44 batch 5, decision 7: F44-074). A
// message a user reads names a user's document by its URL on GitHub
// (internal/docs), never a plan document, a phase, a ruling or finding
// number, a plan's section, or a path inside the repository: someone who
// installed a binary has no repository, and the plans are history for the
// people building Culprit.
var notForUsers = regexp.MustCompile(strings.Join([]string{
	`[A-Z_]+_PLAN\.md`, `PRODUCTISATION`, `HANDOFF\.md`, // plan documents
	`\bPhase \d`,                  // a phase
	`\bQ\d{2}\b`, `\bF44-\d{3}\b`, // a ruling or a finding
	`§\d`,                      // a plan's section
	`(?:^|[^/\w])docs/\w+\.md`, // a repository path, not a URL
}, "|"))

// Every string literal in the binary's own non-test Go, cmd/culprit and
// internal/ (the brief names cmd/culprit; the messages internal/ builds
// reach the same user).
func TestNoMessageSendsAUserToAPlanOrARepositoryPath(t *testing.T) {
	found := 0
	for _, dir := range []string{".", filepath.Join("..", "..", "internal")} {
		err := filepath.WalkDir(dir, func(path string, entry fs.DirEntry, err error) error {
			if err != nil {
				return err
			}
			if entry.IsDir() || !strings.HasSuffix(path, ".go") || strings.HasSuffix(path, "_test.go") {
				return nil
			}
			files := token.NewFileSet()
			file, err := parser.ParseFile(files, path, nil, 0)
			if err != nil {
				return err
			}
			found++
			ast.Inspect(file, func(node ast.Node) bool {
				literal, ok := node.(*ast.BasicLit)
				if !ok || literal.Kind != token.STRING {
					return true
				}
				value, err := strconv.Unquote(literal.Value)
				if err != nil {
					return true
				}
				if match := notForUsers.FindString(value); match != "" {
					t.Errorf("%s: %q in %q: name a user's document by its URL (internal/docs), "+
						"never a plan, a phase, a ruling or a repository path",
						files.Position(literal.Pos()), match, value)
				}
				return true
			})
			return nil
		})
		if err != nil {
			t.Fatal(err)
		}
	}
	if found < 50 {
		t.Fatalf("read %d Go files; expected the whole binary", found)
	}
}

// The error a person meets first, with no culprit.yaml, sends them to the
// manifest reference by its URL.
func TestNoManifestSendsAUserToTheReference(t *testing.T) {
	t.Chdir(t.TempDir())
	code, _, stderr := exitOf(t, "check")
	if code != exitError || !strings.Contains(stderr,
		"https://github.com/Josh-Heath123/Culprit/blob/main/docs/MANIFEST.md") {
		t.Errorf("exit %d; the error does not send the user to the manifest reference:\n%s", code, stderr)
	}
}
