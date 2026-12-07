# References

Deep-dive technical documentation for optional follow-up.

## Infrastructure

- [Bootstrap](bootstrap.md): Complete bootstrap setup for both deployment modes
- [Protection strategies](protection-strategies.md): Branch, tag, environment protection
- [Manual environment protection](manual-environment-protection.md): Configure the prod approval gate by hand in the GitHub UI or with gh api
- [Deployment modes](deployment.md): Multi-environment strategy and infrastructure
- [CI/CD workflows](cicd.md): Job graphs, image tagging, reusable workflow inputs and outputs, and customization
- [Claude PR review](claude-pr-review.md): Automated PR review setup: GitHub App, model auth paths, and workflow behavior
- [Bastion and IAP tunnel](bastion.md): Developer access to private-IP Cloud SQL: architecture, access roles, pg_cron bootstrap, health and recovery
- [Environment teardown](environment-teardown.md): Destroy one environment's deployed resources: blockers, temporary edits, and the subnet wait
- [Cloud SQL scaling and reliability](cloud-sql.md): Instance tiers, backups, HA, connection pooling, monitoring
- [Cloud Run concurrency tuning](cloud-run-concurrency-tuning.md): Async runtime model and concurrency sizing

## Security

- [Security posture](security-posture.md): Defense-in-depth rationale and architectural security decisions

## Operations

- [ADK origin check middleware](adk-origin-check-middleware.md): Origin validation, CORS interaction, and ALLOW_ORIGINS configuration
- [Image digest resolution](image-digest-resolution.md): Index vs platform digests, provenance verification, and digest-based debugging
- [OpenTelemetry architecture](opentelemetry-architecture.md): Provider ownership, ADK web UI patch, exporter selection, dependency management

## Development

- [Testing strategy](testing.md): Lane taxonomy and the unit-test guide
- [Integration tests](integration-tests.md): The Postgres + FastAPI lane: coverage, running locally, and CI
- [Smoke tests](smoke-tests.md): The post-deploy lane: live-URL checks, authentication, running locally, and CI
- [Agent evals](agent-evals.md): The full agent-evaluation surface: formats, commands, metrics, and user simulation
- [Code quality](code-quality.md): Tool usage and exclusion strategies
- [Cloud backend options](cloud-backend-options.md): Advanced options for uv run server with cloud backends
- [Docker Compose workflow](docker-compose-workflow.md): Run a local agent against deployed resources: watch mode, IAP tunnel, volumes
- [Dockerfile strategy](dockerfile-strategy.md): Multi-stage builds and optimization
- [MkDocs setup](mkdocs-setup.md): Documentation site setup and customization

← [Back to Documentation](../README.md)
