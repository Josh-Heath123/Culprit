// SPDX-FileCopyrightText: 2026 Joshua Heath
// SPDX-License-Identifier: AGPL-3.0-only

// Package docs names the user's documents a message sends someone to, by
// their URL on GitHub (Phase 44 batch 5, F44-074). Someone who installed
// a binary has no repository, so never a path inside one.
//
// The links point at main's documents, so an older binary may show newer
// text (docs/LIMITS.md says so). Each name's file is held to exist by
// this package's test.
package docs

// Base is where the user's documents are published.
const Base = "https://github.com/Josh-Heath123/Culprit/blob/main/docs/"

// The documents a message may send a user to.
const (
	Manifest    = Base + "MANIFEST.md"
	Guide       = Base + "GUIDE.md"
	Install     = Base + "INSTALL.md"
	Limits      = Base + "LIMITS.md"
	Permissions = Base + "PERMISSIONS.md"
	Probes      = Base + "PROBES.md"
	// ExtractorProtocol: how an extractor talks to culprit.
	ExtractorProtocol = Base + "EXTRACTOR_PROTOCOL.md"
)
