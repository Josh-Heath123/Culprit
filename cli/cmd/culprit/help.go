// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

package main

import (
	"fmt"
	"runtime/debug"
	"strings"
	"text/template"

	"github.com/spf13/cobra"
)

// The help a person reads first (Phase 44 batch 5, decision 5).

// newVersionCommand prints what --version prints (F44-032), from cobra's
// own version template, so the two can never differ.
func newVersionCommand() *cobra.Command {
	return &cobra.Command{
		Use:   "version",
		Short: "Print this binary's version",
		Long:  "Prints what culprit --version prints: the version stamped into this build, or dev, and the commit it was built from with whether that tree was clean.",
		Args:  cobra.NoArgs,
		RunE: func(command *cobra.Command, _ []string) error {
			root := command.Root()
			version, err := template.New("version").Parse(root.VersionTemplate())
			if err != nil {
				return err
			}
			return version.Execute(command.OutOrStdout(), root)
		},
	}
}

// examples: every command a person runs, one or more lines each (F44-073).
// TestEveryCommandAUserRunsHasAnExample fails on a command without one.
var examples = map[string]string{
	"culprit intent": `  culprit intent
  culprit intent --format json --want http_routes,config_keys`,
	"culprit check": `  culprit check
  culprit check --fail-on breaks_request_path --format sarif -o culprit.sarif`,
	"culprit env capture": `  culprit env capture staging -o staging.capture
  culprit env capture production --format text`,
	"culprit diff": `  culprit diff staging production
  culprit diff staging.capture production.capture --format json`,
	"culprit probe": `  culprit probe --list
  culprit probe connection:orders-api->payments-api --env staging
  culprit probe "http:orders-api/GET /orders" --env staging -p probe.http.latency \
      --input base_url=http://orders.internal:8080
  culprit probe component:orders-api -p probe.net.tls_validity --env staging \
      --input host=orders.example.com --input port=443`,
	"culprit diagnose": `  culprit diagnose "http:orders-api/POST /orders" --env staging
  culprit diagnose orders-api --env production --from web --reference staging`,
	"culprit verify": `  culprit verify inv-49e9046ba15924f9 --change image:orders-api
  culprit verify inv-49e9046ba15924f9 --change config:orders-api/DATABASE_URL --from web`,
	"culprit agent": `  culprit agent --config agent.yaml --audit audit.log
  culprit agent --config agent.yaml --audit audit.log --tasks ./tasks --once`,
	"culprit agent init":   `  culprit agent init --config agent.yaml`,
	"culprit agent pair":   `  culprit agent pair --config agent.yaml --code <code an admin made>`,
	"culprit agent verify": `  culprit agent verify audit.log`,
	"culprit mcp": `  culprit mcp
  claude mcp add culprit -- culprit mcp -f /path/to/culprit.yaml`,
	"culprit version": `  culprit version`,
	// cobra's own commands.
	"culprit help":                  `  culprit help diagnose`,
	"culprit completion bash":       `  culprit completion bash > /etc/bash_completion.d/culprit`,
	"culprit completion fish":       `  culprit completion fish > ~/.config/fish/completions/culprit.fish`,
	"culprit completion powershell": `  culprit completion powershell | Out-String | Invoke-Expression`,
	"culprit completion zsh":        `  culprit completion zsh > "${fpath[1]}/_culprit"`,
}

// withExamples sets each runnable command's example from the table.
func withExamples(root *cobra.Command) {
	root.InitDefaultHelpCmd()
	root.InitDefaultCompletionCmd()
	var walk func(*cobra.Command)
	walk = func(command *cobra.Command) {
		if example, ok := examples[command.CommandPath()]; ok && command.Runnable() {
			command.Example = strings.TrimRight(example, "\n")
		}
		for _, child := range command.Commands() {
			walk(child)
		}
	}
	walk(root)
}

// describeVersion is what --version prints after "culprit version": the
// stamped version, then the commit and whether the tree was clean, from the
// build information Go records when it builds inside a git checkout
// (F44-069). A build with none (a test binary, a tree without .git, or
// -buildvcs=false) says so rather than guess.
func describeVersion(version string, settings []debug.BuildSetting) string {
	revision, modified := "", ""
	for _, setting := range settings {
		switch setting.Key {
		case "vcs.revision":
			revision = setting.Value
		case "vcs.modified":
			modified = setting.Value
		}
	}
	if revision == "" {
		return version + " (commit unknown: built without version control information)"
	}
	if len(revision) > 12 {
		revision = revision[:12]
	}
	tree := "clean tree"
	if modified == "true" {
		tree = "uncommitted changes"
	}
	return fmt.Sprintf("%s (commit %s, %s)", version, revision, tree)
}

func versionString() string {
	info, ok := debug.ReadBuildInfo()
	if !ok {
		return describeVersion(Version, nil)
	}
	return describeVersion(Version, info.Settings)
}
