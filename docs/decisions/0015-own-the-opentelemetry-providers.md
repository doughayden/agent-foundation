---
status: accepted
date: 2026-12-18
---

# 0015: Own the OpenTelemetry providers and keep user content off Cloud Run stdout

How the server sets up and exports traces, logs and metrics, which sampler records agent turns, and where user content may appear.

## Context

Decided in #224, 2026-11-06, with the sampler from #368, 2026-11-13, and the stdout rule from #370, 2026-11-13.

Before #224, ADK and the template both configured OpenTelemetry, and live checks against the dev project found the two fighting:

- With the web UI on, `get_fast_api_app()` set the global logger provider first, so the template's logger provider was refused and no application logs or GenAI events reached Cloud Logging
- Setting any `OTEL_EXPORTER_OTLP_*` endpoint sent ADK down a path that built its own OTLP/HTTP providers, and the web UI's processors, passed in the same call, were dropped
- `CloudLoggingExporter` was deprecated upstream in favor of OTLP to the Telemetry API
- Nothing set a meter provider, so ADK's GenAI metrics went nowhere
- Deployed logs landed on `generic_task`, outside the Cloud Run service's Logs tab

ADK 2.14.0 then began continuing the W3C `traceparent` header on every request. Cloud Run adds that header to every request but marks at most 0.1 requests per second per instance sampled, and the SDK's default `ParentBased(ALWAYS_ON)` sampler follows the flag, so almost every agent turn went unrecorded. No agent span reached Cloud Trace in any environment after the bump.

Separately, ADK's `LoggingPlugin` prints every callback with `print()`, including user prompts, model replies and tool arguments. On Cloud Run that output lands in Cloud Logging outside both `LOG_LEVEL` and the content-capture mode, so stage and prod, set to `NO_CONTENT`, still logged user content.

## Options

### Let ADK configure telemetry (otel_to_cloud)

- Good, because it needs no template code
- Bad, because ADK owns the providers and builds different ones depending on which variables are set
- Bad, because logs never attach to a provider set elsewhere, and the web UI's processors drop on some paths

### Cloud exporters per signal

- Good, because each exporter writes to its Google product directly
- Bad, because `CloudLoggingExporter` is deprecated, and each signal needs its own client, credentials and dependency

### App-owned providers, OTLP gRPC to the Telemetry API

- Good, because one module decides every provider, exporter, resource and sampler, whatever variables are set
- Good, because one endpoint and one credential path carry all three signals, and logs land on `cloud_run_revision`
- Bad, because it monkey-patches ADK's private `api_server._setup_telemetry` to attach only the web UI's processors
- Bad, because Google Cloud becomes the only supported backend

## Decision

Chosen option: "App-owned providers, OTLP gRPC to the Telemetry API", because only the application can guarantee every signal reaches Google on every path. `configure_telemetry()` in `telemetry.py` builds the tracer, logger and meter providers and sets them globally before `get_fast_api_app()`, and the patched ADK setup adds only the web UI's processors to them. Every exporter targets the Telemetry API explicitly over TLS with Application Default Credentials, so the SDK's `OTEL_EXPORTER_OTLP_*` endpoint variables cannot redirect it. Metrics export only when the resource has `cloud.region`, since the Telemetry API rejects metric points without a location. A consumer who wants another backend replaces `telemetry.py`.

The tracer provider samples with `ParentBased(root=ALWAYS_ON, remote_parent_not_sampled=ALWAYS_ON)`, so every agent turn is recorded under Cloud Run's trace ID whatever Cloud Run sampled. The standard `OTEL_TRACES_SAMPLER` replaces it for services whose volume calls for ratio sampling.

User content reaches deployed telemetry only through the capture mode. `build_plugins()` in `plugins.py` registers `LoggingPlugin` only when `K_CONFIGURATION` is unset, which keeps it in local runs and the eval lane and off every Cloud Run service. The check reads the Cloud Run variable directly, since gating on the capture mode would make `agent.py`, which ADK's loader imports, depend on `ServerEnv`.

## Consequences

- Good, because traces, logs, GenAI events and metrics reach Google from `uv run server` and Cloud Run alike, with the web UI's trace view intact
- Good, because request logs, application logs and agent spans share one trace ID on Cloud Run
- Good, because the capture mode is the one control for user content in deployed telemetry
- Bad, because the ADK patch must be checked against each ADK release until ADK attaches processors to already-set providers on every path
- Bad, because recording every turn grows Cloud Trace volume and cost with traffic, until a consumer sets `OTEL_TRACES_SAMPLER`
- Bad, because a consumer deploying outside Cloud Run sees `LoggingPlugin` print there, user content included
- Neutral, because `adk web`, `adk api_server` and `adk run` skip this setup and use ADK's own

## Sources

- [#224](https://github.com/doughayden/agent-foundation/issues/224): provider ownership and export
- [#368](https://github.com/doughayden/agent-foundation/issues/368): the sampler under Cloud Run's unsampled `traceparent`
- [#370](https://github.com/doughayden/agent-foundation/issues/370): `LoggingPlugin` off Cloud Run
- [google/adk-python#3548](https://github.com/google/adk-python/pull/3548): ADK reusing an initialized tracer provider
- [Cloud Run: trace sampling](https://cloud.google.com/run/docs/trace)
- `configure_telemetry()` and `build_sampler()` in `telemetry.py`, `build_plugins()` in `plugins.py`
- [OpenTelemetry architecture](../references/opentelemetry-architecture.md)

← [Back to Decisions](README.md) | [Documentation](../README.md)
