---
status: accepted
date: 2026-12-18
---

# 0009: Evaluate the agent with ADK's evaluator, in process

How the eval gates score the agent, and what they run it through.

## Context

Decided in #104, 2026-06-15 (PR #201). App-aware execution followed in #212, 2026-07-11 (PR #223), the judge merge gate in #213, 2026-07-27 (PR #241), and the comparison with agents-cli in #454, 2026-12-18 (PR #458).

Evals are the only tests that catch a change in the agent's behavior. ADK ships an evaluator in `google-adk` that reads ADK's own `EvalSet` format with no adapter. Its deterministic metrics, `tool_trajectory_avg_score` and ROUGE `response_match_score`, are local scorers that cost nothing; the `*_v1` metrics call an LLM judge or the Vertex AI evaluation service.

Three findings shaped the gate:

- The `adk eval` CLI exited 0 even when cases failed (checked against google-adk 1.33.0 source in #104), so a gate built on it would always pass. `AgentEvaluator` under pytest raises `AssertionError` on a score below threshold and fails the build.
- The deployed server runs an `App`, the root agent plus plugins. Every stock eval surface unwrapped it to the bare root agent at the time ([google/adk-python#5503](https://github.com/google/adk-python/issues/5503)), so evals scored a different agent than production.
- Driving the deployed server over `/run_sse` can't feed the judge metrics that read `app_details` (developer instructions and tool declarations), which ADK fills only in process from the model request.

Google's agents-cli 2.0 later shipped its own scorer that ports ADK's metric semantics and reads this template's eval sets over HTTP, but only a core subset of ADK's eval config.

## Options

### `adk eval` CLI in CI

- Good, because it reads the same eval sets and configs as every other surface
- Bad, because its exit code couldn't fail a build

### ADK's `AgentEvaluator` under pytest, in process

- Good, because a sub-threshold score fails the test and the job
- Good, because it runs the full `App` and fills `app_details` for the judges
- Good, because it reads every criterion and option ADK documents
- Neutral, because it needs Vertex AI credentials, so the lane runs in CI or a developer's own terminal

### Live HTTP driver against the deployed service

- Good, because it scores the exact deployed revision
- Bad, because the judges that read `app_details` get empty context
- Bad, because a gate needs a deploy before it can run

### agents-cli's scorer

- Good, because it adds run comparison and failure clustering
- Bad, because it serves the agent over HTTP and refuses parts of ADK's eval config, like Python custom metrics
- Bad, because the gates would follow a second tool's release line

## Decision

Chosen option: "ADK's `AgentEvaluator` under pytest, in process", because it fails a build on a regression and scores the same `App` the deployed server runs.

- The `deterministic` marker gates every pull request (`tests/eval/data/test_config.json`)
- The `judge` marker gates every merge to `main` through `judge-eval.yml` (`full_eval_config.json`), blocking in production mode and reporting only in dev-only mode
- Inference builds the eval runner from the agent module's `app` attribute, so plugins run during evals
- The `adk eval` CLI and the `adk web` eval tab stay for authoring and exploring; they read the same files

## Consequences

- Good, because one set of eval files serves the gates, the CLI and the web UI
- Good, because the deterministic gate costs nothing and doesn't flake
- Good, because agents-cli reads the same eval sets unchanged for comparing runs
- Bad, because judge scores vary between runs, so the judge gate gates merges, not pull requests
- Bad, because every run of the judge gate costs model calls

## Sources

- #104, PR #201: harness and deterministic pull request gate
- #212, PR #223: App-aware in-process execution
- #213, PR #241: reusable judge merge gate
- #454, PR #458: relationship to agents-cli
- `tests/eval/test_agent_eval.py`, `.github/workflows/judge-eval.yml`
- [ADK: Evaluate](https://adk.dev/evaluate/)
- [Agent evals](../references/agent-evals.md)

← [Back to Decisions](README.md) | [Documentation](../README.md)
