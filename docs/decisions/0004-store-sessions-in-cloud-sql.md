---
status: accepted
date: 2026-12-18
---

# 0004: Store sessions in Cloud SQL through DatabaseSessionService

Which backend holds the agent's conversation sessions in deployed environments.

## Context

Decided in #115, 2026-03-23, implemented in #123.

The template first stored sessions in Vertex AI Agent Engine through `VertexAiSessionService`. Its `get_session()` fetched every event of a session and sliced the list on the client, so `num_recent_events` trimmed the prompt but not the fetch. Sessions could not be queried, so nobody could debug state or run analytics on them, and persistence depended on a managed service whose implementation and pricing the template could not see.

ADK also ships `DatabaseSessionService`, backed by SQLAlchemy, and `get_fast_api_app()` routes a `postgresql://` session URI to it with no application code.

## Options

### Agent Engine sessions

- Good, because there is no database to run
- Bad, because a bounded fetch still reads every event
- Bad, because sessions cannot be queried with standard tools

### Cloud SQL Postgres through DatabaseSessionService

- Good, because the fetch limit runs in SQL on the server
- Good, because standard Postgres tooling can query, inspect and back up sessions
- Neutral, because authentication still uses IAM, through the Cloud SQL Auth Proxy, with no passwords
- Bad, because the template owns a database: sizing, backups, retention and networking

## Decision

Chosen option: "Cloud SQL Postgres through DatabaseSessionService", because it bounds session reads on the server and makes sessions inspectable, at the cost of running a database the template already knows how to provision.

Terraform builds the session URI from the instance it creates, and Cloud Run reaches the instance through an Auth Proxy sidecar with automatic IAM authentication. Memory stays on Agent Engine. A consumer can still point `SESSION_SERVICE_URI` at an `agentengine://` URI to use Agent Engine sessions.

## Consequences

- Good, because sessions are rows a developer can query while debugging
- Bad, because the session tables grow without bound, since `DatabaseSessionService` has no server-side TTL ([0007: Expire sessions with a pg_cron DELETE sweep](0007-expire-sessions-with-a-pg-cron-sweep.md))
- Bad, because the database needs private networking and developer access ([0005: Keep Cloud SQL on private IP behind an IAP bastion](0005-keep-cloud-sql-on-private-ip.md))

## Sources

- #115, #123
- `terraform/main/database.tf`
- [Cloud SQL scaling and reliability](../references/cloud-sql.md)
- [Cloud backend options: Select Agent Engine for sessions](../references/cloud-backend-options.md#select-agent-engine-for-sessions)
- [ADK sessions](https://google.github.io/adk-docs/sessions/session/)

← [Back to Decisions](README.md) | [Documentation](../README.md)
