# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

# Multi-stage: build the SPA with Node, then serve it from a Caddy image
# that also reverse-proxies to the api container — see Caddyfile's
# comment for why this is one image/container, not build-artifact-plus-
# separate-nginx.

FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .

# Baked in at build time (Vite env vars are compile-time, not runtime).
# "/api" is a same-origin relative path — Caddy's reverse proxy makes it
# resolve correctly regardless of what {$DOMAIN} actually is, so this
# never needs to change per-deployment.
ARG VITE_API_URL=/api
ENV VITE_API_URL=${VITE_API_URL}
# Where this build's source is, linked from every page (AGPL-3.0 section 13:
# a modified copy run as a service offers its users its own source). Set it
# to your fork when you change Culprit (LICENSING.md).
ARG VITE_SOURCE_URL=https://github.com/Josh-Heath123/Culprit
ENV VITE_SOURCE_URL=${VITE_SOURCE_URL}
RUN npm run build

# Caddy, rebuilt from source. The binary in the published caddy:2-alpine
# image is compiled with whatever Go toolchain and module versions it
# shipped with, and on 2026-09-11 Trivy found 12 CRITICAL/HIGH CVEs in it
# (Go stdlib, golang.org/x/crypto, golang.org/x/net, grpc) with no newer
# upstream image to move to. Building the same Caddy release on a current
# toolchain with those modules pinned forward removes them instead of
# accepting them in .trivyignore. Same Go as cli/Dockerfile.
#
# From a committed module graph (F44-093, Phase 44 batch 4): caddy/ holds
# the go.mod, go.sum and main.go that `xcaddy build v2.11.7` (xcaddy
# v0.4.7) generated once, since moved to v2.11.9 by Dependabot (Q51), with
# --replace golang.org/x/net@v0.62.0 (it fixes CVE-2026-78661, x/net/html,
# HIGH), still behind its fix in what v2.11.9 asks for. go-jose/v4's pin
# was dropped when v2.11.9 asked for its v4.1.6 itself; a replace that does
# not raise the graph's own choice fails scripts/tests/test_caddy_build.py.
# Go asks the checksum database
# only for a module missing from go.sum, and -mod=readonly makes a missing
# entry fail the build rather than fetch one, so an outage of
# sum.golang.org no longer fails this build; the module proxy is still
# needed. The flags are xcaddy's own. Dependabot keeps caddy/ current
# (.github/dependabot.yml); when a bump lands, drop any replace the new
# Caddy release already satisfies.
FROM golang:1.27-alpine AS caddy
WORKDIR /src/caddy
COPY caddy/go.mod caddy/go.sum caddy/main.go ./
RUN CGO_ENABLED=0 go build -mod=readonly -o /usr/bin/caddy \
      -ldflags "-w -s" -trimpath -tags nobadger,nomysql,nopgx .
# Caddy runs as a user other than root in the final stage (F44-088), and
# keeps ports 80 and 443 through this file capability, set here so the
# final image carries no setcap; COPY --from keeps it. (Docker itself lets
# any user bind a low port inside a container; another runtime may not.)
RUN apk add --no-cache libcap && setcap cap_net_bind_service=+ep /usr/bin/caddy

FROM caddy:2-alpine
# c-ares/curl/libcurl in the published caddy:2-alpine image lag Alpine's
# own patched package index — re-running apk upgrade at build time picks
# up whatever's actually current in the repo instead of what shipped in
# the base image. The caddy binary itself is replaced below, from the
# stage above.
RUN apk update && apk upgrade --no-cache
COPY --from=caddy /usr/bin/caddy /usr/bin/caddy
COPY --from=build /app/dist /srv
COPY Caddyfile /etc/caddy/Caddyfile
# Not root (F44-088): Caddy writes only its certificates and autosaved
# config, under /data and /config (XDG_DATA_HOME, XDG_CONFIG_HOME), which
# become this user's. A volume made before this keeps root's ownership:
# docs/UPGRADING.md.
RUN addgroup -S caddy && adduser -S -D -H -G caddy caddy \
    && chown -R caddy:caddy /data /config
USER caddy
