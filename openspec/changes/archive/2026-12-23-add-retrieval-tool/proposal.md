# Proposal

## Why

The template agent's only substantive tool, `get_current_time`, returns a live clock value, so no eval case has a fixed correct answer. That keeps `final_response_match_v2` out of the judge gate (removed in #213 after it scored exactly 0.5 on every run) and leaves `hallucinations_v1` with only a timestamp dict to check answers against. Issue #239 adds a retrieval tool over a corpus shipped in the repo so eval cases get deterministic answers and the template demonstrates retrieval-augmented answering, the agent pattern consumers build most.

## What Changes

- Add a semantic search tool over a small Markdown corpus about a fictional company, registered beside `get_current_time` and `load_memory`
- Build the retriever from LangChain parts: `MarkdownHeaderTextSplitter`, `GoogleGenerativeAIEmbeddings` on Vertex AI, and `InMemoryVectorStore`
- Add `uv run build-index`, a project script that embeds the corpus and writes the serialized index next to it; the generated index is committed
- Record a fingerprint of the corpus, embedding model and vector size with the index, and fail the unit lane when the committed index no longer matches
- Load the index from disk on first search, so importing `agent.py` needs no network or credentials
- Return search results in the shape ADK's `DiscoveryEngineSearchTool` uses, and return failures as an error status instead of raising
- Add judge-gate eval cases on the retrieval path with fixed reference answers, and restore `final_response_match_v2` for them
- Add three runtime dependencies: `langchain-core`, `langchain-text-splitters`, `langchain-google-genai`
- Record the choice of an in-repo retriever over Vertex AI Search in an ADR
- No breaking changes: the tool, corpus and eval cases are illustrative agent code; `uv run build-index` is a new documented command, an additive change to a covered surface

## Capabilities

### New Capabilities

- `document-retrieval`: how the agent searches the shipped corpus: the tool's inputs, result and error shapes, and loading the index without network access at import
- `retrieval-index`: how the corpus index is built, committed and kept in step with the corpus and embedding model

### Modified Capabilities

None. `openspec/specs/` holds no specs yet.

## Impact

- Code: `tools.py` (search tool), `agent.py` (registration), `prompt.py` (when to search), a new retrieval module in the package for index loading and building, a corpus folder in the package
- Commands: new `[project.scripts]` entry `build-index` in `pyproject.toml`
- Dependencies: three LangChain packages in `pyproject.toml` and `uv.lock`; `langchain-google-genai` must resolve against the `google-genai` version ADK pins
- Tests: unit tests with a fake embedder and the index fingerprint test; new judge eval cases and their config in `tests/eval/data/`
- CI cost: the merge-time judge gate runs more cases, each scored over `JUDGE_NUM_RUNS` runs
- Docker image: the corpus and index ship inside `src/`, which the image already copies
- Docs: `docs/references/agent-evals.md`, `docs/development.md`, AGENTS.md Consumer extension points, a new ADR in `docs/decisions/`
- Runtime: one Vertex AI embedding call per search, using the credentials the agent's model calls already need
