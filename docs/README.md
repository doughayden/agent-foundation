# 🤖 Agent Foundation Documentation

**Opinionated, production-ready LLM Agent deployment with enterprise-grade infrastructure.**

This template provides a complete foundation for building and deploying LLM Agents to production. Get automated CI/CD, managed state persistence, custom observability, and proven cloud infrastructure out of the box.

Built for teams who need to move beyond prototypes and ship production AI agents with confidence.

## Key Features

- 🐳 **Optimized Docker builds** - Multi-stage uv builds; code changes push only a kilobyte-sized layer
- 🏗️ **Automated CI/CD** - GitHub Actions + Terraform with smart PR automation
- 🌎 **Multi-environment deployments** - Production-grade dev/stage/prod isolation
- 💾 **Database sessions** - Cloud SQL Postgres for durable conversation state
- 🔭 **Custom observability** - OpenTelemetry with full trace-log correlation
- 🏰 **Hardened Cloud SQL** - Private IP only, IAM database auth, enforced TLS and Auth Proxy
- 🔐 **Workload Identity Federation** - CI/CD authentication (no service account keys)

---

## Documentation Guide

## First Time Setup

- [Getting Started](getting-started.md) - Prerequisites, local run, bootstrap, deploy
- [Environment Variables](environment-variables.md) - Complete configuration reference

## Development

- [Development](development.md) - Local workflow, testing, code quality, deployed resources
- [Infrastructure](infrastructure.md) - Deployment modes, CI/CD, protection strategies, IaC
- [GitHub setup](github-setup.md) - The `main` ruleset, code owners, squash title and release App
- [Release a version](releasing.md) - Release PRs, hotfixes and the changelog
- [Promote to production](promoting.md) - Production promotion, rollback and deleting a release

## Operations

- [Observability](observability.md) - OpenTelemetry traces and logs
- [Troubleshooting](troubleshooting.md) - Common issues and solutions

## Syncing Upstream Changes

- [Template Management](template-management.md) - Syncing upstream agent-foundation changes
- [Public Contract](public-contract.md) - What stays stable within a major version

## References

Deep dives for optional follow-up:

### Infrastructure
- [Bootstrap](references/bootstrap.md) - Complete bootstrap setup for both deployment modes
- [Protection Strategies](references/protection-strategies.md) - Branch, tag, environment protection
- [Deployment Modes](references/deployment.md) - Multi-environment strategy and infrastructure
- [CI/CD Workflows](references/cicd.md) - Job graphs, image tagging, reusable workflow inputs and outputs, and customization
- [Claude PR Review](references/claude-pr-review.md) - Automated PR review setup: GitHub App, model auth paths, and workflow behavior
- [Cloud SQL Scaling and Reliability](references/cloud-sql.md) - Instance tiers, backups, HA, connection pooling, monitoring
- [Cloud Run Concurrency Tuning](references/cloud-run-concurrency-tuning.md) - Async runtime model and concurrency sizing

### Security
- [Security Posture](references/security-posture.md) - Defense-in-depth rationale and architectural security decisions

### Operations
- [ADK Origin Check Middleware](references/adk-origin-check-middleware.md) - Origin validation, CORS interaction, and ALLOW_ORIGINS configuration
- [Image Digest Resolution](references/image-digest-resolution.md) - Index vs platform digests, provenance verification, and digest-based debugging
- [OpenTelemetry Architecture](references/opentelemetry-architecture.md) - Provider ownership, ADK web UI patch, exporter selection, dependency management

### Development
- [Testing Strategy](references/testing.md) - Lane taxonomy and the unit-test guide
- [Integration Tests](references/integration-tests.md) - The Postgres + FastAPI lane: coverage, running locally, and CI
- [Smoke Tests](references/smoke-tests.md) - The post-deploy lane: live-URL checks, authentication, running locally, and CI
- [Agent Evals](references/agent-evals.md) - The full agent-evaluation surface: formats, commands, metrics, and user simulation
- [Code Quality](references/code-quality.md) - Tool usage and exclusion strategies
- [Cloud Backend Options](references/cloud-backend-options.md) - Advanced options for uv run server with cloud backends
- [Docker Compose Workflow](references/docker-compose-workflow.md) - Run a local agent against deployed resources: watch mode, IAP tunnel, volumes
- [Dockerfile Strategy](references/dockerfile-strategy.md) - Multi-stage builds and optimization
- [MkDocs Setup](references/mkdocs-setup.md) - Documentation site setup and customization
