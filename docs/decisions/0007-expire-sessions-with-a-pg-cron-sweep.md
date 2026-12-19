---
status: accepted
date: 2026-12-18
---

# 0007: Expire sessions with a pg_cron DELETE sweep

How the template keeps the Cloud SQL session tables from growing without bound.

## Context

Decided in #182, 2026-06-04, implemented in #183, with the case against partition expiry written down in #184 the same day.

ADK's `DatabaseSessionService` has no server-side TTL, so the `sessions` and `events` tables grow as a deployment ages, and storage and backup size grow with them. Nothing in the template reclaimed that space.

Partition expiry, dropping time-bucketed partitions under pg_partman, is the usual retention mechanism for append-only tables. It fits a table whose schema the project owns and whose time key never changes. The session tables are neither:

- ADK owns the schema, and Postgres accepts `PARTITION BY` only at table creation, so partitioning means recreating the tables and keeping a divergent copy of upstream's DDL through every ADK schema change
- Retention means idle for a period, so the partition key would have to be `update_time`, which changes on every event append; partitioning on it moves rows between partitions on the hot write path, which surfaces as serialization errors on concurrent updates, and partitioning on the creation time would drop sessions that are still active
- A partitioned table needs the partition key in every primary key and unique constraint, and ADK's session primary key has no timestamp

## Options

### Cleanup in the application

- Good, because it needs no database extension
- Bad, because it adds application code and a schedule the app has to run

### A pg_cron DELETE sweep

- Good, because retention runs in the database and the app sees ADK's unmodified schema
- Good, because one statement deletes a stale session and its events cascade through the foreign key
- Neutral, because `update_time` has no index, so each run scans the table, but the sweep bounds the table to the retention window
- Bad, because a DELETE costs more than dropping a partition once delete volume is large

### Partition expiry with pg_partman

- Good, because dropping a partition is cheap at any volume
- Bad, because it fails all three conditions above
- Bad, because pg_partman's maintenance is usually scheduled through pg_cron anyway, so it keeps all of the same provisioning

## Decision

Chosen option: "A pg_cron DELETE sweep", because it bounds growth with no application code and no change to ADK's schema.

Terraform enables the `cloudsql.enable_pg_cron` flag. The bastion's cloud-init creates the extension and schedules a daily `session-cleanup` job that deletes sessions idle past the retention window. Retention and schedule are named constants at the top of the bootstrap script, and a change to them replaces the bastion so the job is scheduled again.

The default retention is 90 days. The floor is the backup window: retention shorter than that deletes a session no backup could restore. 90 days also sits past Cloud Logging's default 30-day retention, so the database keeps sessions that have aged out of logs.

## Consequences

- Good, because storage and backup size stay bounded with no application code
- Good, because the retention window is one constant a consumer can tune
- Bad, because the job lives in the bastion's bootstrap, so the bastion must boot after a retention or schedule change
- Unverified: whether delete volume ever outgrows the daily sweep; the first lever is batching the DELETE through a `ctid` subquery, a job-command change with no schema change

## Sources

- #182, #183, #184
- `terraform/main/database.tf`, `terraform/main/templates/bastion-cloud-init.yaml`
- [Cloud SQL scaling and reliability: Scheduled session cleanup](../references/cloud-sql.md#scheduled-session-cleanup)
- [Cloud SQL pg_cron](https://cloud.google.com/sql/docs/postgres/extensions#pg_cron), [PostgreSQL explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html)

← [Back to Decisions](README.md) | [Documentation](../README.md)
