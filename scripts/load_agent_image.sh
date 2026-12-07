#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

# Loads the agent image into a kind cluster's node and fails unless the node
# then lists it. Called by scripts/check_agent_recipes.sh; its own file so
# the guard can be tested without a cluster (scripts/tests/
# test_load_agent_image.py).
#
# Through an archive: `kind load docker-image` reports success and leaves
# nothing on the node when Docker keeps images in its containerd store (CI
# run 42804120023: ImagePullBackOff on docker.io/library/culprit-agent:ci).
#
# The import has also once returned 0 and left nothing on the node (F44-007,
# main's run 44881325932), on the same runner image and versions a green run
# used. Accepted as a first occurrence, and made attributable: when the
# guard fires it prints what would explain it — kind's version, what the
# node's containerd holds, the archive's index.json and the import's own
# output. Never a retry.
#
# Usage: scripts/load_agent_image.sh <kind-cluster> <image> <work-dir>
set -euo pipefail

cluster="${1:?usage: load_agent_image.sh <kind-cluster> <image> <work-dir>}"
image="${2:?usage: load_agent_image.sh <kind-cluster> <image> <work-dir>}"
work="${3:?usage: load_agent_image.sh <kind-cluster> <image> <work-dir>}"
node="$cluster-control-plane"
archive="$work/agent-image.tar"
import_log="$work/kind-load.log"
: > "$import_log"

diagnostics() {
    echo "==> the agent image is not on the kind node; what would explain it (F44-007)"
    echo "--- kind version"
    kind version 2>&1 || true
    echo "--- ctr -n k8s.io images ls, on $node"
    docker exec "$node" ctr -n k8s.io images ls 2>&1 || true
    echo "--- index.json, in $archive"
    tar -xOf "$archive" index.json 2>&1 || true
    echo
    echo "--- kind load image-archive's own output"
    if [ -s "$import_log" ]; then cat "$import_log"; else echo "(it printed nothing)"; fi
}

docker save "$image" -o "$archive"
kind load image-archive "$archive" --name "$cluster" 2>&1 | tee "$import_log"
if ! docker exec "$node" crictl images | grep -F "${image%%:*}"; then
    diagnostics
    echo "FAIL: the agent image is not on the kind node" >&2
    exit 1
fi
