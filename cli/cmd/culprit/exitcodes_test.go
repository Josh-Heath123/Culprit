// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

package main

import (
	"bytes"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/spf13/cobra"
)

// One convention for exit codes (Phase 44 batch 5, F44-035 and F44-018):
// 0 clean, 1 a result a pipeline should stop on, 2 could not run, 3 ran
// but nothing was checked. One table in the code, and every command's
// help states its codes from it.

// exitOf runs the binary's own entry point, so the code is the one a
// shell sees, and returns it with what reached stderr.
func exitOf(t *testing.T, arguments ...string) (int, string, string) {
	t.Helper()
	var stdout, stderr bytes.Buffer
	code := execute(arguments, &stdout, &stderr)
	return code, stdout.String(), stderr.String()
}

func runnable(root *cobra.Command) []*cobra.Command {
	var found []*cobra.Command
	var walk func(*cobra.Command)
	walk = func(command *cobra.Command) {
		if command.Runnable() {
			found = append(found, command)
		}
		for _, child := range command.Commands() {
			walk(child)
		}
	}
	walk(root)
	return found
}

func TestEveryCommandStatesItsExitCodes(t *testing.T) {
	root := newRootCommand()
	root.InitDefaultHelpCmd()
	root.InitDefaultCompletionCmd()
	commands := runnable(root)
	if len(commands) < 12 {
		t.Fatalf("found %d runnable commands; expected every one", len(commands))
	}
	seen := map[string]bool{}
	for _, command := range commands {
		path := command.CommandPath()
		seen[path] = true
		section, ok := exitCodesHelp(path)
		if !ok {
			t.Errorf("%s has no entry in exitCodes", path)
			continue
		}
		codes := exitCodes[path]
		if _, ok := codes[exitOK]; !ok {
			t.Errorf("%s: the table gives no meaning for 0", path)
		}
		for code := range codes {
			if code < exitOK || code > exitNothingChecked {
				t.Errorf("%s: code %d is not one of the four", path, code)
			}
		}
		if !strings.Contains(command.Long, section) {
			t.Errorf("%s: its help does not state its codes from the table:\n%s", path, command.Long)
		}
		if strings.Count(command.Long, "Exit codes") != 1 {
			t.Errorf("%s: its help states exit codes %d times; only the table's section may",
				path, strings.Count(command.Long, "Exit codes"))
		}
	}
	for path := range exitCodes {
		if !seen[path] {
			t.Errorf("exitCodes names %q, which is not a command", path)
		}
	}
}

// A help a person asks for shows the section.
func TestHelpShowsTheExitCodes(t *testing.T) {
	code, stdout, _ := exitOf(t, "check", "--help")
	if code != exitOK || !strings.Contains(stdout, "Exit codes:\n  0  clean") ||
		!strings.Contains(stdout, "\n  3  no fact was extracted") {
		t.Errorf("culprit check --help (exit %d) does not state its codes:\n%s", code, stdout)
	}
}

const nothingFixture = `version: 1
components:
  - name: app
    kind: service
environments:
  staging:
    adapter: process
    components:
      app: {}
  production:
    adapter: process
    components:
      app: {}
`

func writeNothingFixture(t *testing.T) string {
	t.Helper()
	path := filepath.Join(t.TempDir(), "culprit.yaml")
	if err := os.WriteFile(path, []byte(nothingFixture), 0o600); err != nil {
		t.Fatal(err)
	}
	return path
}

// F44-018: each way a command can run and check nothing exits 3, and says
// why on stderr. Each exited 0 before.
func TestACommandThatCheckedNothingExitsThree(t *testing.T) {
	cases := []struct {
		name      string
		arguments func(manifest string) []string
		why       string
	}{
		{
			"check, with no fact extracted",
			func(manifest string) []string { return []string{"check", "-f", manifest, "--no-plugins"} },
			"no fact was extracted",
		},
		{
			"env capture, with nothing granted",
			func(manifest string) []string {
				return []string{"env", "capture", "staging", "-f", manifest, "--format", "text"}
			},
			"holds no fact",
		},
		{
			"diff, with neither capture holding a fact",
			func(manifest string) []string {
				return []string{"diff", "staging", "production", "-f", manifest, "--no-plugins"}
			},
			"neither environment",
		},
		{
			"probe, with every reading refused",
			func(manifest string) []string {
				return []string{"probe", "component:app", "-f", manifest, "--env", "staging",
					"-p", "probe.net.tcp_connect", "--input", "host=127.0.0.1", "--input", "port=9", "--no-plugins"}
			},
			"no reading passed or failed",
		},
	}
	for _, each := range cases {
		t.Run(each.name, func(t *testing.T) {
			manifest := writeNothingFixture(t)
			code, stdout, stderr := exitOf(t, each.arguments(manifest)...)
			if code != exitNothingChecked {
				t.Fatalf("exit %d, want %d\nstdout:\n%s\nstderr:\n%s", code, exitNothingChecked, stdout, stderr)
			}
			if !strings.Contains(stderr, "culprit: nothing was checked: ") || !strings.Contains(stderr, each.why) {
				t.Errorf("stderr does not say why nothing was checked (%q):\n%s", each.why, stderr)
			}
		})
	}

	t.Run("agent verify, on a log with no entries", func(t *testing.T) {
		log := filepath.Join(t.TempDir(), "audit.log")
		if err := os.WriteFile(log, nil, 0o600); err != nil {
			t.Fatal(err)
		}
		code, stdout, stderr := exitOf(t, "agent", "verify", log)
		if code != exitNothingChecked || !strings.Contains(stderr, "no entries") {
			t.Errorf("exit %d, want %d\nstdout:\n%s\nstderr:\n%s", code, exitNothingChecked, stdout, stderr)
		}
	})
}

// What did check something keeps its code.
func TestACommandThatCheckedSomethingKeepsItsCode(t *testing.T) {
	code, _, stderr := exitOf(t, "check", "-f",
		filepath.Join("..", "..", "testdata", "fixtures", "react-web", "culprit.yaml"), "--no-plugins")
	if code != exitOK {
		t.Errorf("a clean repository with facts: exit %d, want 0\n%s", code, stderr)
	}
	code, _, _ = exitOf(t, "check", "--fail-on", "catastrophic")
	if code != exitError {
		t.Errorf("a bad flag: exit %d, want 2", code)
	}
}
