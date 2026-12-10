# SPDX-FileCopyrightText: 2026 Joshua Heath
# SPDX-License-Identifier: AGPL-3.0-only

"""Culprit's dashboard API (Phase 7, minimal — see api/app/incidents/).

Distinct from app/ingest_gateway (Phase 3, a separate uvicorn process on
its own port): this is the read-mostly API Phase 8's frontend talks to.
"""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from dotenv import load_dotenv

load_dotenv()

import os  # noqa: E402
import time  # noqa: E402

import structlog  # noqa: E402
from arq.connections import RedisSettings, create_pool  # noqa: E402
from fastapi import Depends, FastAPI, Request  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from opentelemetry import trace  # noqa: E402
from opentelemetry.trace import Status, StatusCode  # noqa: E402
from slowapi.middleware import SlowAPIMiddleware  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from starlette.responses import Response  # noqa: E402

from app.agents.config import (  # noqa: E402
    AGENT_ADMIN_DATABASE_URL,
    AGENT_GATEWAY_DATABASE_URL,
    AGENT_REGISTRAR_DATABASE_URL,
)
from app.agents.router import router as agents_router  # noqa: E402
from app.auth.config import AUTH_SERVICE_DATABASE_URL  # noqa: E402
from app.auth.dependencies import require_admin, require_auth  # noqa: E402
from app.auth.router import router as auth_router  # noqa: E402
from app.auth.users_router import router as users_router  # noqa: E402
from app.body_limits import BodyLimitMiddleware  # noqa: E402
from app.divergences.config import DIVERGENCE_WRITER_DATABASE_URL  # noqa: E402
from app.divergences.router import router as divergences_router  # noqa: E402
from app.errors import install as install_error_handlers  # noqa: E402
from app.facts.config import FACT_WRITER_DATABASE_URL  # noqa: E402
from app.facts.router import router as facts_router  # noqa: E402
from app.incidents.config import API_READER_DATABASE_URL, REDIS_URL  # noqa: E402
from app.incidents.limiter import limiter  # noqa: E402
from app.incidents.router import router as incidents_router  # noqa: E402
from app.investigations.config import INVESTIGATION_WRITER_DATABASE_URL  # noqa: E402
from app.investigations.router import router as investigations_router  # noqa: E402
from app.memory.router import router as memory_router  # noqa: E402
from app.model.capture_config import CAPTURE_WRITER_DATABASE_URL  # noqa: E402
from app.model.captures_router import router as captures_router  # noqa: E402
from app.model.router import router as model_router  # noqa: E402
from app.narrations.router import router as narrations_router  # noqa: E402
from app.observability import configure_observability  # noqa: E402
from app.outcomes.router import router as outcomes_router  # noqa: E402
from app.postmortems.config import POSTMORTEM_WRITER_DATABASE_URL  # noqa: E402
from app.postmortems.router import router as postmortems_router  # noqa: E402
from app.readings.config import PROBE_WRITER_DATABASE_URL  # noqa: E402
from app.readings.router import router as readings_router  # noqa: E402
from app.registry.config import REGISTRY_ADMIN_DATABASE_URL  # noqa: E402
from app.verifications.config import VERIFICATION_WRITER_DATABASE_URL  # noqa: E402
from app.verifications.router import router as verifications_router  # noqa: E402
from app.version import VERSION, commit  # noqa: E402

configure_observability("culprit-api")

tracer = trace.get_tracer("culprit.api")
access_logger = structlog.get_logger("api.access")


def cors_origins(raw: str) -> list[str]:
    """Origins from a comma-separated list, each trimmed, empties dropped
    (F44-050): "https://a.example, https://b.example" names two origins,
    not one and " https://b.example", which no browser sends."""
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


#: Comma-separated list of origins allowed to call this API — the Vite
#: dev server's default port locally, overridable for any other frontend
#: origin (a deployed dashboard, a different local port).
CORS_ALLOW_ORIGINS = cors_origins(os.environ.get("CORS_ALLOW_ORIGINS", "http://localhost:5173"))


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = create_async_engine(API_READER_DATABASE_URL)
    app.state.session_factory = async_sessionmaker(engine, expire_on_commit=False)
    # Phase 14: a second engine, under registry-admin, only for the
    # model router's writes (component/connection writes, ingest keys,
    # accepting or dismissing a topology suggestion). api-reader (above)
    # stays read-only and is what every GET /model/* uses — see
    # app/model/router.py. Phase 30 removed the /services alias that
    # first used this engine; the role and its env var keep their names.
    registry_engine = create_async_engine(REGISTRY_ADMIN_DATABASE_URL)
    app.state.registry_session_factory = async_sessionmaker(registry_engine, expire_on_commit=False)
    # Phase 16: a third engine, under auth-service, for /auth/login,
    # /auth/change-password, and every /users write. app.state.session_factory
    # (api-reader, above) stays read-only and is what require_auth's own
    # disabled-user check uses (app/auth/dependencies.py) — only writes
    # need this one.
    auth_engine = create_async_engine(AUTH_SERVICE_DATABASE_URL)
    app.state.auth_session_factory = async_sessionmaker(auth_engine, expire_on_commit=False)
    # Phase 18: a fourth engine, under postmortem-writer, for every
    # /postmortems write. GET /postmortems stays on api-reader (above),
    # which already has SELECT on postmortems. Explicitly capped (unlike
    # the three engines above, which predate this being called out) —
    # docs/SELF_HOSTED_PLAN.md Phase 18 Known Trap 4: this VM is an
    # Always Free shape and Postgres's default max_connections isn't
    # generous, and this is now the fourth connection pool in one
    # process, not the third the plan was written against.
    postmortem_engine = create_async_engine(
        POSTMORTEM_WRITER_DATABASE_URL, pool_size=5, max_overflow=5
    )
    app.state.postmortem_session_factory = async_sessionmaker(
        postmortem_engine, expire_on_commit=False
    )
    # Phase 28: a fifth engine, under fact-writer, for POST
    # /facts/captures. INSERT-only on captures/intent_facts and nothing
    # on configured_facts/readings -- a new role rather than a widened
    # one, see app/facts/config.py. Capped like postmortem_engine above,
    # and smaller: capture uploads are occasional CI events, not
    # interactive traffic, so a large pool would only consume
    # max_connections on an Always Free VM to sit idle.
    fact_engine = create_async_engine(FACT_WRITER_DATABASE_URL, pool_size=2, max_overflow=3)
    app.state.fact_session_factory = async_sessionmaker(fact_engine, expire_on_commit=False)
    # Phase 29: POST /divergences/captures, under the same fact-writer
    # role (see app/divergences/config.py for why that reuse is
    # sanctioned rather than a rule broken). Its own engine and its own
    # session factory, so a transaction in one upload is never visible to
    # the other.
    divergence_engine = create_async_engine(
        DIVERGENCE_WRITER_DATABASE_URL, pool_size=2, max_overflow=3
    )
    app.state.divergence_session_factory = async_sessionmaker(
        divergence_engine, expire_on_commit=False
    )
    # Phase 30: POST /captures, under capture-writer -- INSERT on
    # captures/configured_facts and nothing else, a new role rather than a
    # third reuse of fact-writer (see app/model/capture_config.py). The
    # two GETs under /captures stay on api-reader above. Capped like the
    # other CI-facing pools: captures are occasional, not interactive.
    # hide_parameters: a failing insert must not log its bound parameters,
    # which for an allowlisted config key include the granted literal.
    capture_engine = create_async_engine(
        CAPTURE_WRITER_DATABASE_URL, pool_size=2, max_overflow=3, hide_parameters=True
    )
    app.state.capture_session_factory = async_sessionmaker(capture_engine, expire_on_commit=False)
    # Phase 31: POST /readings, under probe-writer -- INSERT on readings
    # and nothing else, a new role again rather than the third reuse
    # .claude/rules/database.md warns about (see app/readings/config.py).
    # GET /probes needs no database at all, and neither does the run
    # endpoint, which refuses. Capped like the other agent-facing pools.
    # hide_parameters for the same reason the capture engine sets it: a
    # failing insert must not log its bound parameters, and a reading's
    # `measured` and `evidence` are the JSONB a third-party probe's output
    # arrives in. Phase 30 shipped this engine's sibling without it and
    # the audit caught it; the same omission here would be the same defect.
    probe_engine = create_async_engine(
        PROBE_WRITER_DATABASE_URL, pool_size=2, max_overflow=3, hide_parameters=True
    )
    app.state.probe_writer_session_factory = async_sessionmaker(
        probe_engine, expire_on_commit=False
    )
    # Phase 32 part 2: POST /investigations, as investigation-writer.
    # hide_parameters for the same reason as the probe engine above: an
    # investigation carries readings, whose JSONB is a probe's output.
    investigation_engine = create_async_engine(
        INVESTIGATION_WRITER_DATABASE_URL, pool_size=2, max_overflow=3, hide_parameters=True
    )
    app.state.investigation_writer_session_factory = async_sessionmaker(
        investigation_engine, expire_on_commit=False
    )
    # Phase 34 part 2: POST /investigations/{id}/verifications, as
    # verification-writer. hide_parameters: a verification carries readings.
    verification_engine = create_async_engine(
        VERIFICATION_WRITER_DATABASE_URL, pool_size=2, max_overflow=3, hide_parameters=True
    )
    app.state.verification_writer_session_factory = async_sessionmaker(
        verification_engine, expire_on_commit=False
    )
    # Phase 33 part 2: the agent routes, one engine per role
    # (migrations/versions/d7a3e5f1b9c2_agents.py). hide_parameters: a
    # registration carries a public key and a pairing code, an audit entry
    # a probe's reason.
    agent_engines = {
        name: create_async_engine(url, pool_size=2, max_overflow=3, hide_parameters=True)
        for name, url in (
            ("agent_admin", AGENT_ADMIN_DATABASE_URL),
            ("agent_registrar", AGENT_REGISTRAR_DATABASE_URL),
            ("agent_gateway", AGENT_GATEWAY_DATABASE_URL),
        )
    }
    for name, agent_engine in agent_engines.items():
        setattr(
            app.state,
            f"{name}_session_factory",
            async_sessionmaker(agent_engine, expire_on_commit=False),
        )
    # For POST /incidents/{id}/regenerate-root-cause and POST/PATCH
    # /postmortems to enqueue arq jobs by name — this API process never
    # runs arq jobs itself.
    app.state.arq_pool = await create_pool(RedisSettings.from_dsn(REDIS_URL))
    yield
    await app.state.arq_pool.aclose()
    await engine.dispose()
    await registry_engine.dispose()
    await auth_engine.dispose()
    await postmortem_engine.dispose()
    await fact_engine.dispose()
    await divergence_engine.dispose()
    await capture_engine.dispose()
    await probe_engine.dispose()
    await investigation_engine.dispose()
    await verification_engine.dispose()
    for agent_engine in agent_engines.values():
        await agent_engine.dispose()


app = FastAPI(title="Culprit API", lifespan=lifespan)
app.state.limiter = limiter


# Every error in one shape, {"detail": ...}, the 429 included (F44-044),
# logged where it is answered (Phase 10: no silent 429s); and a 422 must
# not echo the request body: a rejected capture bundle would otherwise
# write the credential it was refused for into this API's access log and
# the caller's CI log. See app/errors.py.
install_error_handlers(app)
# Every request body held to its route's cap, bulk or small (F44-043, as
# Q49 ruled): see app/body_limits.py. Added first, so it is the innermost
# middleware and its 413 is still logged and traced by the outer ones.
app.add_middleware(BodyLimitMiddleware)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ALLOW_ORIGINS,
    # Phase 14: the registry router (since replaced by
    # app/model/router.py) was the first thing in this API to use
    # PATCH/DELETE at all — every route
    # before it was GET/POST only, so this list was never exercised
    # against them. Without this, the frontend's Settings > Services
    # page would 405 on every disable/enable, revoke, or update, purely
    # from the browser's own CORS preflight, not from FastAPI routing.
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["*"],
)


@app.middleware("http")
async def observability_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """One span + one structured access-log line per request. Added
    last, so it's the outermost middleware and wraps CORS/rate-limiting
    too — every request gets a trace, including ones short-circuited
    before reaching a route. Specific failure reasons (auth, rate limit)
    are logged at their own raise sites (app/auth/, the handler above),
    not reconstructed here from the response — the response itself here
    is generic on purpose for auth (see app/auth/router.py)."""
    start = time.perf_counter()
    with tracer.start_as_current_span(f"{request.method} {request.url.path}") as span:
        span.set_attribute("http.method", request.method)
        span.set_attribute("http.route", request.url.path)
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000
        span.set_attribute("http.status_code", response.status_code)
        if response.status_code >= 400:
            span.set_status(Status(StatusCode.ERROR))
        # request_bytes: the body's declared size (Content-Length; 0 when
        # none), which scripts/request_sizes.py reads in CI to measure the
        # largest body a legitimate client sends (F44-043).
        declared = request.headers.get("content-length", "")
        access_logger.info(
            "http_request",
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=round(duration_ms, 2),
            request_bytes=int(declared) if declared.isdigit() else 0,
        )
        return response


# Status only, for anyone and for the compose health checks: no credential
# and no database, so it answers whenever the process does. Q55 (ruled
# 2026-12-08): the version and commit are not here, because a public commit
# tells anyone which advisories apply to this server.
@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


# F44-069, behind a sign-in since Q55: which version and commit this control
# plane runs, for a bug report and for a person checking what a deploy put
# there. Any signed-in user; no database beyond the sign-in. See app/version.py.
@app.get("/version", dependencies=[Depends(require_auth)])
async def version() -> dict[str, str]:
    return {"version": VERSION, "commit": commit()}


app.include_router(auth_router)
app.include_router(incidents_router, dependencies=[Depends(require_auth)])
# Phase 16: registry and user-management writes now require the admin
# role, not just any authenticated session — require_admin is a thin
# wrapper over require_auth (app/auth/dependencies.py), so this is the
# only line either router needed to change.
# Phase 27: the system model (/model/components, /model/connections,
# /model/graph, /model/apply). Same admin gate and the same two engines
# the Phase 14 registry router used. Phase 30 (field 6) removed that
# router's /services alias; ingest keys and topology suggestions, the two
# things only it served, moved under /model with it.
app.include_router(model_router, dependencies=[Depends(require_admin)])
app.include_router(users_router, dependencies=[Depends(require_admin)])
# Phase 18: not admin-only, unlike registry/users above — any
# authenticated team member may read and write postmortems.
app.include_router(postmortems_router, dependencies=[Depends(require_auth)])
# Phase 21 (docs/AI_NATIVE_PLAN.md): no router-level dependency here,
# unlike every router above — app/memory/router.py gates each endpoint
# individually, since POST /ai-change-records needs require_auth_or_agent
# instead of require_auth and a router-level dependency can't be opted
# out of per-route. See that module's own docstring.
app.include_router(memory_router)
# Phase 28 (docs/DIAGNOSTIC_PLAN.md): POST /facts/captures. No
# router-level dependency, and for a different reason than memory_router
# above -- this one is not authenticated by a user session at all. It
# takes a project token (app/facts/dependencies.py), declared per-route,
# so that adding an endpoint here later cannot inherit a credential
# nobody chose for it.
app.include_router(facts_router)
# Phase 29: POST /divergences/captures. Same reasoning as facts_router
# immediately above -- a project token, declared per route.
app.include_router(divergences_router)
# Phase 30: /captures. POST takes the project token, the two GETs a user
# session -- declared per route, as above, for the same reason.
app.include_router(captures_router)
# Phase 31: /readings and /probes. Same per-route rule -- POST /readings
# takes an agent's signature (Phase 33 part 2; it took the project token
# until then), the two /probes routes a user session. POST /probes/{id}/run
# answers 503: probes run in an agent, as tasks addressed to it.
app.include_router(readings_router)
# Phase 32 part 2. No router-level dependency, as for readings: the upload
# takes the project token, the reads a user session, declared per route.
app.include_router(investigations_router)
# Phase 33 part 2: pairing, allowances, tasks and the audit log. Per route
# again: an admin's session, a pairing code, or an agent's signature.
app.include_router(agents_router)
# Phase 34 part 2: verifications (the write takes the project token or an
# agent's signature, the read a user session — per route) and the outcomes
# they make (a user session).
app.include_router(verifications_router)
app.include_router(outcomes_router)
# Phase 35 part 2: an investigation's narration (a user session; read-only —
# only the worker's narrator writes one).
app.include_router(narrations_router)
