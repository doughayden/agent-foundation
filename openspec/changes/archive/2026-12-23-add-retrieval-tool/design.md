# Design

## Context

See proposal.md for motivation and #239 for the full issue. Current state that shapes the approach:

- `agent.py` builds `root_agent` with `FunctionTool(get_current_time)` and `load_memory_tool`, and stays settings-free so ADK's loader can import it before `.env` handling matters. `tools.py` returns `{"status", "code", "message", ...}` dicts and never raises to the model.
- Both eval gates read one eval set, `tests/eval/data/template_agent.evalset.json` (two time cases). The deterministic gate scores it with `test_config.json`, the judge gate with `full_eval_config.json` over `JUDGE_NUM_RUNS` runs. Criteria are set-wide: each config's rubrics name `get_current_time`, and the time cases' references are clock-free, so `final_response_match_v2` cannot join `full_eval_config.json` without failing on them again.
- `docs/public-contract.md` covers which config file gates which marker; adding a config file is additive.
- The Docker image copies `src/` as a layer, so non-Python files under the package ship with it.
- Vertex AI backend selection uses `GOOGLE_GENAI_USE_ENTERPRISE`, `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION` (`docs/environment-variables.md`); `.env.example` sets the location to `global`.
- `.pre-commit-config.yaml` runs `end-of-file-fixer`, `trailing-whitespace` and `check-added-large-files` (500 KB default) over every file.
- LangChain's Google provider page states `langchain-google-genai` 4.0.0 and later runs on the `google-genai` SDK and supports the Vertex AI backend; `VertexAIEmbeddings` in `langchain-google-vertexai` is deprecated in favor of `GoogleGenerativeAIEmbeddings`.

## Goals / Non-Goals

**Goals:**
- A retriever a reader recognizes as standard LangChain, small enough to read in one sitting
- No embedding of the corpus at runtime, at import, or in the unit lane
- Eval cases with fixed references that `final_response_match_v2` and `hallucinations_v1` can score
- A drop-in path to Vertex AI Search through the shared result shape

**Non-Goals:**
- Production retrieval: persistent vector databases, hybrid search, reranking, query rewriting or hypothetical-answer expansion, incremental indexing, PDF or other non-Markdown loaders (the model composes the query, and the embedding task types cover the question-to-statement gap)
- Retrieval in the deterministic PR gate
- A Terraform resource or any deployed infrastructure for retrieval

## Decisions

### Architecture decisions (each gets an ADR)

1. **Retrieve from an in-repo index built with LangChain, not Vertex AI Search** (new ADR 0025, supersedes none). `VertexAiSearchTool`'s built-in path leaves only grounding metadata in the session, is Gemini-only, and its `bypass_multi_tools_limit` swap to `DiscoveryEngineSearchTool` still needs a deployed data store before `uv run server` or the eval lane runs. ADK's `FilesRetrieval` (LlamaIndex) embeds the corpus in its constructor on every import and returns a bare string. A hand-rolled keyword lookup avoids the dependency but demonstrates a pattern nobody ships. LangChain's splitter, embeddings and in-memory store are the most widely recognized retrieval parts and keep the tool a plain function call.
2. **Commit the precomputed index, guarded by a fingerprint test** (new ADR 0026, supersedes none). Alternatives: build in the Docker build (needs Vertex credentials in the image build, and the eval lane still needs its own copy), or a gitignored cache built on first run (every Cloud Run cold start re-embeds the corpus). Committing a generated file follows the `uv.lock` pattern: a tool writes it, a check enforces it, nobody edits it. Google's `adk-recipes` `genmedia-for-commerce` recipe commits precomputed embeddings and embeds queries live the same way.

### Design decisions

- **Layout.** Corpus documents in `src/agent_foundation/knowledge_base/*.md`; the index (`index.json`) and fingerprint (`index.meta.json`) beside them. A new `retrieval.py` module owns the corpus path, the embedding constants, the fingerprint, chunking, index loading and the `build_index()` entry point. `tools.py` holds the tool function and maps store results to the result shape, keeping the tool next to `get_current_time` as AGENTS.md's extension table expects.
- **Tool.** `async def search_knowledge_base(query: str) -> dict[str, Any]`, registered as `FunctionTool(search_knowledge_base)`. Its docstring is the model-facing description. Success returns `{"status": "success", "code": ..., "message": ..., "results": [{"title", "url", "content"}]}`; failures return `status: "error"` with codes for an empty query, an index failure and a search failure. The extra `code` and `message` keys follow `get_current_time`; the `status` and `results` keys match `DiscoveryEngineSearchTool`.
- **Result fields.** `title` is `<document title>: <section heading>` (the document title from its `#` heading); `url` is `<file name>#<section slug>`; `content` is the section text. `MAX_RESULTS = 3`, a module constant.
- **Chunking.** `MarkdownHeaderTextSplitter` on `#` and `##`, keeping one chunk per `##` section with the document title and heading in metadata, and a stable chunk id of `<file stem>#<heading>` so `InMemoryVectorStore` keys stay identical across rebuilds. Content before the first `##` is dropped; corpus authoring rules in the docs say to put all facts under `##` sections.
- **Embeddings.** `GoogleGenerativeAIEmbeddings` with `EMBEDDING_MODEL = "gemini-embedding-001"` and `EMBEDDING_DIMENSIONS = 256`, both module constants, never settings, since the index only matches the model that built it. 256 dimensions keeps the committed index near 100 KB for a corpus of about 15 sections, well under `check-added-large-files`, and loses nothing measurable at this corpus size. Documents embed with the retrieval-document task type and queries with the retrieval-query task type, the class's defaults for `embed_documents` and `embed_query`. The client is created by a cached factory on first use with `vertexai=True` passed explicitly: the class's backend detection reads only the deprecated `GOOGLE_GENAI_USE_VERTEXAI`, not the `GOOGLE_GENAI_USE_ENTERPRISE` the template sets, so without the flag it falls back to the Developer API and fails without an API key. Project and location resolve from `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION`, the variables ADK's model calls use.
- **Loading.** A `functools.cache`d loader calls `InMemoryVectorStore.load(path, embedding=...)` on the first search. A concurrent first search can load twice; both loads are identical local reads, so no lock.
- **Fingerprint.** `index.meta.json` holds `corpus_sha256` (SHA-256 over each corpus file's name and bytes, in sorted name order), `embedding_model`, `embedding_dimensions` and `chunk_count`. The unit test recomputes all three inputs from the corpus and constants and compares. The search path also refuses (index error status) an index whose recorded model or size differs from the constants, so a mismatch never reaches a query.
- **Build script.** `[project.scripts] build-index = "agent_foundation.retrieval:build_index"`. It loads `.env` with the same `load_dotenv(find_dotenv(usecwd=True))` call `initialize_environment()` uses, builds the store in memory, and writes both files only after every embedding call succeeds, so a failed build leaves the committed files untouched. It takes an embeddings argument internally so the unit lane drives it with a fake embedder.
- **Generated-file hygiene.** `InMemoryVectorStore.dump()` writes indented JSON with no final newline; `build_index()` appends one, so the generated file passes `end-of-file-fixer` and `trailing-whitespace` as written (indented `json.dump` emits no trailing spaces) and needs no hook exclusions. The corpus Markdown passes the hooks once when written. `.gitattributes` marks the index `linguist-generated=true` so pull request diffs collapse it.
- **Corpus.** Four short employee-handbook documents for a fictional outdoor-gear company (travel and expenses, time off, equipment and returns, company history), each with three to five `##` sections holding specific, checkable facts (amounts, counts, dates, names). The subject is illustrative and replaceable; the docs say how to swap it.
- **Prompt.** `ROOT_AGENT_INSTRUCTION` gains a behavior: search the knowledge base for questions about the company, answer only from the results, and name the source section. `get_current_time` guidance is unchanged.
- **Eval cases in their own set and config.** A new `knowledge_base.evalset.json` with three single-turn cases, one fact each from the travel, gear and history documents. The first five judge runs (2026-12-20) dropped two planned cases: a question the corpus does not answer left `hallucinations_v1` unscored, since the reply makes no claim to check, and a parental leave answer drew an occasional `safety_v1` flag against its 1.0 threshold and a new `knowledge_base_eval_config.json` with `final_response_match_v2`, `hallucinations_v1`, `safety_v1`, and rubric criteria written for retrieval. A new `judge`-marked test in `tests/eval/test_agent_eval.py` scores it over `JUDGE_NUM_RUNS` runs, reusing the existing judge test's structure. The time eval set and both existing configs stay unchanged. Alternative rejected: one shared set and `full_eval_config.json`, which brings back #213's failure on the time cases. `docs/public-contract.md` gains the new config file in its Eval gate list (additive).
- **Tests.** Unit tests in `tests/unit/test_retrieval.py` and `tests/unit/test_tools.py` use `DeterministicFakeEmbedding` at 256 dimensions over a temporary corpus for chunking, build, load and search, plus error paths with a patched failing embedder and a missing index. The fingerprint test runs against the real committed corpus and index. An import test confirms `agent.py` imports with credentials unset and network calls patched to fail. The live embedding path is covered by the eval lane, which already holds Vertex AI credentials.

## Risks / Trade-offs

- [The `google-genai` range `langchain-google-genai` requires may conflict with ADK's pin] → resolve in the first task with `uv add`; if it conflicts, stop and bring the conflict back before writing code
- [`gemini-embedding-001` may not serve from the `global` location] → verify in the first live build; if it doesn't, add an `EMBEDDING_LOCATION` constant and pass it to the client, recorded in ADR 0025's Updates
- [Model answers from pretraining without searching] → the fictional corpus has no pretraining footprint, and the tool-use rubric fails a turn that skips the search
- [Judge cost grows with three cases over `JUDGE_NUM_RUNS` runs on every merge] → measure one judge run and state the per-merge increase in the pull request
- [`final_response_match_v2` stays flaky on paraphrased answers] → references state facts in one short sentence; validate over at least 5 judge runs before merging, as #239 requires
- [Consumers growing the corpus push the index past 500 KB] → the docs name the size check and the dimension constant as the lever
- [The index diff is noisy on rebuild] → it changes only when the corpus, model or size changes, and `.gitattributes` collapses it

## Migration Plan

Additive. A consumer syncing this release gets the tool, corpus, index and eval set; replacing the corpus means editing the Markdown and running `uv run build-index`. Rollback is a revert; no deployed state changes.
