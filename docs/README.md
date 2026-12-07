# 🤖 Agent Foundation documentation

**Opinionated, production-ready LLM Agent deployment with enterprise-grade infrastructure.**

This template provides a complete foundation for building and deploying LLM Agents to production. Get automated CI/CD, managed state persistence, custom observability, and proven cloud infrastructure out of the box.

Built for teams who need to move beyond prototypes and ship production AI agents with confidence.

## Key features

- 🐳 **Optimized Docker builds** - Multi-stage uv builds; code changes push only a kilobyte-sized layer
- 🏗️ **Automated CI/CD** - GitHub Actions + Terraform with smart PR automation
- 🌎 **Multi-environment deployments** - Production-grade dev/stage/prod isolation
- 💾 **Database sessions** - Cloud SQL Postgres for durable conversation state
- 🔭 **Custom observability** - OpenTelemetry with full trace-log correlation
- 🏰 **Hardened Cloud SQL** - Private IP only, IAM database auth, enforced TLS and Auth Proxy
- 🔐 **Workload Identity Federation** - CI/CD authentication (no service account keys)

---

## Documentation guide

## First time setup

- [Getting started](getting-started.md): Prerequisites, local run, bootstrap, deploy
- [Environment variables](environment-variables.md): Complete configuration reference

## Development

- [Development](development.md): Local workflow, testing, code quality, deployed resources
- [Infrastructure](infrastructure.md): Deployment modes, CI/CD, protection strategies, IaC
- [GitHub setup](github-setup.md): The `main` ruleset, code owners, squash title and release App
- [Release a version](releasing.md): Release PRs, hotfixes and the changelog
- [Promote to production](promoting.md): Production promotion, rollback and deleting a release
- [Spec-driven changes](spec-driven-changes.md): Plan, build and archive a change with OpenSpec and your AI assistant
- [Decisions](decisions/README.md): Architecture decision records, and how changes keep them current

## Operations

- [Observability](observability.md): OpenTelemetry traces and logs
- [Troubleshooting](troubleshooting.md): Common issues and solutions

## Syncing upstream changes

- [Template management](template-management.md): Syncing upstream agent-foundation changes
- [Public contract](public-contract.md): What stays stable within a major version

## References

Deep dives for optional follow-up:

### Infrastructure
- [Bootstrap](references/bootstrap.md): Complete bootstrap setup for both deployment modes
- [Protection strategies](references/protection-strategies.md): Branch, tag, environment protection
- [Deployment modes](references/deployment.md): Multi-environment strategy and infrastructure
- [CI/CD workflows](references/cicd.md): Job graphs, image tagging, reusable workflow inputs and outputs, and customization
- [Claude PR review](references/claude-pr-review.md): Automated PR review setup: GitHub App, model auth paths, and workflow behavior
- [Cloud SQL scaling and reliability](references/cloud-sql.md): Instance tiers, backups, HA, connection pooling, monitoring
- [Cloud Run concurrency tuning](references/cloud-run-concurrency-tuning.md): Async runtime model and concurrency sizing

### Security
- [Security posture](references/security-posture.md): Defense-in-depth rationale and architectural security decisions

### Operations
- [ADK origin check middleware](references/adk-origin-check-middleware.md): Origin validation, CORS interaction, and ALLOW_ORIGINS configuration
- [Image digest resolution](references/image-digest-resolution.md): Index vs platform digests, provenance verification, and digest-based debugging
- [OpenTelemetry architecture](references/opentelemetry-architecture.md): Provider ownership, ADK web UI patch, exporter selection, dependency management

### Development
- [Testing strategy](references/testing.md): Lane taxonomy and the unit-test guide
- [Integration tests](references/integration-tests.md): The Postgres + FastAPI lane: coverage, running locally, and CI
- [Smoke tests](references/smoke-tests.md): The post-deploy lane: live-URL checks, authentication, running locally, and CI
- [Agent evals](references/agent-evals.md): The full agent-evaluation surface: formats, commands, metrics, and user simulation
- [Code quality](references/code-quality.md): Tool usage and exclusion strategies
- [Cloud backend options](references/cloud-backend-options.md): Advanced options for uv run server with cloud backends
- [Docker Compose workflow](references/docker-compose-workflow.md): Run a local agent against deployed resources: watch mode, IAP tunnel, volumes
- [Dockerfile strategy](references/dockerfile-strategy.md): Multi-stage builds and optimization
- [MkDocs setup](references/mkdocs-setup.md): Documentation site setup and customization
