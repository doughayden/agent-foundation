---
status: rejected
date: 2026-12-18
---

# 0023: Make readiness depend on the database

Whether the Cloud Run readiness probe checks the session database, so traffic routes away from an instance that cannot reach it.

## Context

Decided in #310, 2026-11-17.

`/health` in `server.py` returns ok whenever the process answers HTTP, and the Cloud Run startup and readiness probes both call it. An instance that loses its Cloud SQL session database keeps passing readiness and fails requests with 5xx. The unhealthy-instances alert never fires for that case; the error-ratio alert does, later and less specifically.

Cloud Run's readiness probe stops routing new requests to a failing instance without shutting it down, and resumes when the probe passes again.

## Options

### A readiness endpoint that queries the session database

- Good, because Cloud Run routes around one instance that lost the database while others keep it
- Good, because the unhealthy-instances alert would name the failure
- Bad, because the likely failures, Cloud SQL down, an IAM or auth misconfiguration or a network fault, hit every instance at once, leaving Cloud Run nowhere to route
- Bad, because every instance then waits for a passing probe before traffic returns, adding recovery lag
- Bad, because it adds a database query every 10 seconds per instance, and a brief blip could pull every instance out of rotation at once

### Keep /health dependency-free

- Good, because probes stay cheap and a database blip cannot empty the service
- Neutral, because a crashed Auth Proxy sidecar already restarts the instance
- Bad, because a per-instance fault, like a wedged proxy or an exhausted connection pool, keeps receiving traffic until the error-ratio alert fires

## Decision

Rejected: readiness stays dependency-free. The per-instance faults a database check would route around are narrow and have not occurred in any environment, while the common failures affect every instance at once, where the probe adds load and recovery lag without saving requests. The error-ratio alert already fires for a lost database. Revisit if an incident shows a per-instance database fault that readiness would have routed around.

## Consequences

- Good, because probes make no database calls and cannot take every instance out of rotation on a blip
- Bad, because an instance with a wedged proxy or exhausted pool fails its requests until someone acts on the error-ratio alert

## Sources

- [#310](https://github.com/doughayden/agent-foundation/issues/310): proposal and the closing reasoning
- [Cloud Run health checks](https://cloud.google.com/run/docs/configuring/healthchecks)
- `/health` in `server.py`, the probes in `terraform/main/main.tf`, the alert policies in `terraform/main/monitoring.tf`

← [Back to Decisions](README.md) | [Documentation](../README.md)
