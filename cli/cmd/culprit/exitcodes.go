// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

package main

import (
	"fmt"
	"sort"
	"strings"

	"github.com/spf13/cobra"
)

// Exit codes: one convention for every command (Phase 44 batch 5,
// F44-035 and F44-018, as ruled at the review of batch 4).
//
//	0  it ran, and the result is clean
//	1  it ran, and the result is one a pipeline should stop on
//	2  it could not run
//	3  it ran, but nothing was checked
//
// 3 is its own code because a check that compared nothing is not clean,
// and saying so is criterion 2 of the field-readiness plan: on a
// repository the extractors cannot read, `culprit check` used to say "No
// divergences. 0 fact(s) compared" and exit 0, a green CI run that
// checked nothing.
//
// Phase 29 field 7 set 0, 1 and 2 for `check`, correcting Phase 28, which
// had 1 and 2 the other way round; that order holds for every command.
const (
	exitOK             = 0
	exitFindings       = 1
	exitError          = 2
	exitNothingChecked = 3
)

// exitCodes is the one table: for each command a person runs, what each
// code it can return means for that command. Every command's help states
// its codes from here (withExitCodes), and TestEveryCommandStatesItsExitCodes
// fails on a runnable command with no entry, or an entry with no command.
var exitCodes = map[string]map[int]string{
	"culprit intent": {
		exitOK:    "the fact set was printed",
		exitError: "it could not run (no culprit.yaml, a manifest that does not load, a bad flag)",
	},
	"culprit check": {
		exitOK:             "clean: no finding at or above --fail-on",
		exitFindings:       "a finding at or above --fail-on",
		exitError:          "it could not run",
		exitNothingChecked: "no fact was extracted, so nothing was compared (the report's skipped sources say why)",
	},
	"culprit env capture": {
		exitOK:             "the capture holds what the environment's grants let it read",
		exitError:          "it could not run",
		exitNothingChecked: "the capture holds no fact (what was refused or skipped is listed in it)",
	},
	"culprit diff": {
		exitOK:             "clean: no finding at or above --fail-on",
		exitFindings:       "a finding at or above --fail-on",
		exitError:          "it could not run",
		exitNothingChecked: "neither environment's capture holds a fact, so neither was compared",
	},
	"culprit probe": {
		exitOK:             "a reading passed and none failed (or --list printed the catalogue)",
		exitFindings:       "a reading failed",
		exitError:          "it could not run",
		exitNothingChecked: "no reading passed or failed: each was refused or inconclusive, and says why",
	},
	"culprit diagnose": {
		exitOK:       "a complete diagnosis",
		exitFindings: "a partial diagnosis (it says why)",
		exitError:    "it could not run",
	},
	"culprit verify": {
		exitOK:       "verified",
		exitFindings: "any other verdict: not_resolved, changed_underneath or inconclusive",
		exitError:    "it could not run, or the investigation recorded no reading to re-measure",
	},
	"culprit agent": {
		exitOK:    "it stopped cleanly",
		exitError: "it could not run, or stopped on an error",
	},
	"culprit agent init": {
		exitOK:    "the key was written",
		exitError: "it could not run",
	},
	"culprit agent pair": {
		exitOK:    "the agent is paired",
		exitError: "it could not run, or the control plane refused the code",
	},
	"culprit agent verify": {
		exitOK:             "the chain is intact",
		exitFindings:       "the chain is broken (the first bad line is named)",
		exitError:          "the log could not be read",
		exitNothingChecked: "the log has no entries",
	},
	"culprit mcp": {
		exitOK:    "the client closed the session",
		exitError: "it could not run",
	},
	"culprit version": {
		exitOK: "the version was printed",
	},
	// cobra's own commands.
	"culprit help": {
		exitOK: "the help was printed",
	},
	"culprit completion bash": {
		exitOK:    "the script was printed",
		exitError: "it could not run",
	},
	"culprit completion fish": {
		exitOK:    "the script was printed",
		exitError: "it could not run",
	},
	"culprit completion powershell": {
		exitOK:    "the script was printed",
		exitError: "it could not run",
	},
	"culprit completion zsh": {
		exitOK:    "the script was printed",
		exitError: "it could not run",
	},
}

// exitCodesHelp is a command's "Exit codes:" section, from the table.
func exitCodesHelp(path string) (string, bool) {
	codes, ok := exitCodes[path]
	if !ok {
		return "", false
	}
	keys := make([]int, 0, len(codes))
	for code := range codes {
		keys = append(keys, code)
	}
	sort.Ints(keys)
	var section strings.Builder
	section.WriteString("Exit codes:")
	for _, code := range keys {
		fmt.Fprintf(&section, "\n  %d  %s", code, codes[code])
	}
	return section.String(), true
}

// withExitCodes appends each runnable command's section to its help,
// cobra's help and completion commands included, so no command states its
// codes by hand.
func withExitCodes(root *cobra.Command) {
	root.InitDefaultHelpCmd()
	root.InitDefaultCompletionCmd()
	var walk func(*cobra.Command)
	walk = func(command *cobra.Command) {
		if command.Runnable() {
			if section, ok := exitCodesHelp(command.CommandPath()); ok {
				long := command.Long
				if long == "" {
					long = command.Short + "."
				}
				command.Long = strings.TrimRight(long, "\n") + "\n\n" + section
			}
		}
		for _, child := range command.Commands() {
			walk(child)
		}
	}
	walk(root)
}

// nothingCheckedError: the command ran and checked nothing (exit 3). Its
// message says why, on stderr, after whatever the command printed.
type nothingCheckedError struct{ why string }

func (e *nothingCheckedError) Error() string { return "nothing was checked: " + e.why }
