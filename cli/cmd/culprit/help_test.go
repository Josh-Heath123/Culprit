// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

package main

import (
	"regexp"
	"strings"
	"testing"

	"github.com/spf13/cobra"
	"github.com/spf13/pflag"
)

// The help a person reads first (Phase 44 batch 5, decision 5: F44-032,
// F44-033, F44-073).

func allCommands(root *cobra.Command) []*cobra.Command {
	found := []*cobra.Command{root}
	for _, child := range root.Commands() {
		found = append(found, allCommands(child)...)
	}
	return found
}

func fullRoot() *cobra.Command {
	root := newRootCommand()
	root.InitDefaultHelpCmd()
	root.InitDefaultCompletionCmd()
	return root
}

// planDocument is a planning document, a phase or a ruling: history for
// the people building Culprit, never where a user is sent.
var planDocument = regexp.MustCompile(`[A-Z_]+_PLAN\.md|PRODUCTISATION\.md|HANDOFF\.md|\bPhase \d|\bQ\d{2}\b|\bF44-\d{3}\b`)

// F44-032: the root help names every command and what it is for, and no
// plan document.
func TestTheRootHelpNamesEveryCommand(t *testing.T) {
	root := fullRoot()
	for _, command := range root.Commands() {
		name := command.Name()
		if command.Hidden || name == "help" || name == "completion" {
			continue
		}
		if !strings.Contains(root.Long, "culprit "+name) {
			t.Errorf("the root help does not name culprit %s", name)
		}
	}
	if found := planDocument.FindString(root.Long); found != "" {
		t.Errorf("the root help sends a user to %q, a plan document:\n%s", found, root.Long)
	}
}

// F44-032: `culprit version` prints what --version prints.
func TestVersionPrintsWhatTheFlagPrints(t *testing.T) {
	flagCode, flagOut, _ := exitOf(t, "--version")
	commandCode, commandOut, commandErr := exitOf(t, "version")
	if flagCode != exitOK || commandCode != exitOK {
		t.Fatalf("--version exit %d, version exit %d (%s)", flagCode, commandCode, commandErr)
	}
	if flagOut == "" || commandOut != flagOut {
		t.Errorf("culprit version printed %q; --version printed %q", commandOut, flagOut)
	}
}

// F44-033: pflag takes the first backticked text in a usage string as the
// value's name, so "--sign-key openssl genpkey -algorithm ed25519" was the
// help line. No usage of any flag of any command holds a backtick.
func TestNoFlagUsageHoldsABacktick(t *testing.T) {
	for _, command := range allCommands(fullRoot()) {
		check := func(flag *pflag.Flag) {
			if strings.Contains(flag.Usage, "`") {
				t.Errorf("%s --%s: its usage holds a backtick, which pflag reads as the value's name: %q",
					command.CommandPath(), flag.Name, flag.Usage)
			}
		}
		command.Flags().VisitAll(check)
		command.PersistentFlags().VisitAll(check)
	}
}

// F44-073: every command a user runs has an example.
func TestEveryCommandAUserRunsHasAnExample(t *testing.T) {
	for _, command := range allCommands(fullRoot()) {
		if !command.Runnable() || command.Hidden {
			continue
		}
		if strings.TrimSpace(command.Example) == "" {
			t.Errorf("%s has no example", command.CommandPath())
		}
		if !strings.Contains(command.Example, "culprit") {
			t.Errorf("%s: its example runs no culprit command:\n%s", command.CommandPath(), command.Example)
		}
	}
}

// F44-073: probe's targets include http: subjects.
func TestProbeNamesHTTPTargets(t *testing.T) {
	for _, command := range fullRoot().Commands() {
		if command.Name() == "probe" && !strings.Contains(command.Long, "http:") {
			t.Errorf("culprit probe's help names no http: target:\n%s", command.Long)
		}
	}
}
