# Tasks

## 1. Dependencies

- [ ] 1.1 Add `langchain-core`, `langchain-text-splitters` and `langchain-google-genai` (4.0.0 or later) as runtime dependencies with `uv add`, never by hand; verify `uv lock` resolves with ADK's `google-genai` pin unchanged and `uv run python -c "import langchain_google_genai"` succeeds; on a resolver conflict, stop and report it before task 2
- [ ] 1.2 Confirm from the installed `langchain-google-genai` source how `GoogleGenerativeAIEmbeddings` selects the Vertex AI backend (`GOOGLE_GENAI_USE_ENTERPRISE` or an explicit argument), whether it accepts an output dimensionality and task types, and whether its constructor makes a network call; verify by quoting the constructor signature and backend-selection code in this task line

## 2. Retrieval module and index build

- [ ] 2.1 Write the corpus: four Markdown handbook documents for a fictional outdoor-gear company in `src/agent_foundation/knowledge_base/`, each with a `#` title and three to five `##` sections of specific facts; verify every fact sits under a `##` heading and no fact appears in two sections
- [ ] 2.2 Implement `retrieval.py`: corpus path, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS`, `MAX_RESULTS`, chunking with stable ids, the fingerprint, the cached embeddings factory and cached index loader; verify with unit tests in `tests/unit/test_retrieval.py` using `DeterministicFakeEmbedding` for the "Each chunk is a citable section" scenario (ids and metadata stable across two builds) and the "Index loaded once" scenario
- [ ] 2.3 Implement `build_index()` and register `build-index` in `[project.scripts]`; verify with unit tests for the "Rebuild after a corpus edit" scenario (fake embedder, temporary corpus, both files written) and the "Build without credentials" scenario (failing embedder, non-zero exit, existing files byte-identical)
- [ ] 2.4 Make `build_index()` end the index file with a newline, and mark the index `linguist-generated=true` in `.gitattributes`; verify with a unit test that a built index ends in exactly one newline and still loads, and that `uv run pre-commit run --all-files` leaves the corpus and the index from task 2.5 unchanged
- [ ] 2.5 (user-run) Run `uv run build-index` with Vertex AI credentials and commit the index and fingerprint; verify the command succeeds, record the index size, chunk count and date here, and if `gemini-embedding-001` fails on the `global` location, add `EMBEDDING_LOCATION` per design.md Risks before rerunning
- [ ] 2.6 Write the fingerprint test against the committed corpus and index; verify it passes offline for the "Index in step" scenario, and fails with a message naming `uv run build-index` for the "Corpus edited without rebuild" and "Embedding model changed without rebuild" scenarios (temporary corpus copy and patched constants)

## 3. Search tool and agent wiring

- [ ] 3.1 Implement `search_knowledge_base` in `tools.py` with the success shape and the empty-query, index and search-failure error codes; verify with unit tests in `tests/unit/test_tools.py` for the "Results carry title, URL and content", "Result count is capped", "Empty query" (no embedding call), "Embedding service failure" (exception logged, error returned) and "Missing or unreadable index" scenarios, and the "One embedding call per search" scenario with a counting fake embedder
- [ ] 3.2 Register `FunctionTool(search_knowledge_base)` in `agent.py` and add the search behavior to `ROOT_AGENT_INSTRUCTION` in `prompt.py`; verify with a unit test for the "Import without credentials" scenario (credentials env vars removed, network patched to fail, `agent.py` imports and no index read happens) and the existing prompt tests still pass
- [ ] 3.3 Verify the "Question answered from the corpus" scenario end to end with `uv run server` and one question through the web UI or API (user-run, needs Vertex AI credentials); record the question, the tool call and the returned section here
- [ ] 3.4 Run `uv run pre-commit run --all-files` and `uv run pytest --cov --cov-report=term-missing`; verify every hook passes and coverage stays at 100%

## 4. Eval cases

- [ ] 4.1 Add `tests/eval/data/knowledge_base.evalset.json` with three single-turn cases (numeric fact, fact from one section, question the corpus does not answer) whose references state the answer in one short sentence, and `tests/eval/data/knowledge_base_eval_config.json` with `final_response_match_v2`, `hallucinations_v1`, `safety_v1` and retrieval rubrics; verify both files load with `EvalSet.model_validate` and `EvalConfig.model_validate` in a unit test beside the existing eval artifact tests in `tests/unit/test_eval_artifacts.py`
- [ ] 4.2 Add a `judge`-marked test in `tests/eval/test_agent_eval.py` that scores the new set with the new config over `JUDGE_NUM_RUNS` runs; verify `uv run pytest tests/eval --collect-only -m judge` lists it and the existing tests are unchanged
- [ ] 4.3 (user-run) Run `uv run pytest tests/eval -m "judge"` at least 5 times; verify every run passes, record each run's `final_response_match_v2` and `hallucinations_v1` scores, wall time and the date here
- [ ] 4.4 Measure judge cost per merge from one run in task 4.3 (agent and judge model calls added by the new test); verify by recording the counts and the increase over the existing judge test here, for the pull request description

## 5. Decisions and docs

- [ ] 5.1 Write ADR 0025 (retrieve from an in-repo index built with LangChain, not Vertex AI Search) and ADR 0026 (commit the precomputed index, guarded by a fingerprint test) with their Records entries in `docs/decisions/README.md`; verify both follow the README's format, cite their sources, and the Records list numbers them in order
- [ ] 5.2 Update `docs/references/agent-evals.md`: the metric table (`final_response_match_v2` now shipped, in the knowledge base config), the paragraph that says it is absent, the eval set and config list, and the "Limits and gotchas" entry on which metrics suit deterministic versus live-value answers; verify every mention of `final_response_match_v2` in `docs/` matches the shipped state
- [ ] 5.3 Document `uv run build-index` in `docs/development.md`: when to run it, its credential needs, how to replace the corpus, the size check and dimension constant, and the swap to Vertex AI Search through the shared result shape; verify the commands run as written
- [ ] 5.4 Add the knowledge base config file to the Eval gate list in `docs/public-contract.md`, the build command to AGENTS.md Commands, and a "Change the knowledge base" row to AGENTS.md Consumer extension points; verify `grep -rn "knowledge_base" docs/ AGENTS.md` shows each
- [ ] 5.5 Tick #239's acceptance criteria proven by tasks above; verify the issue body shows the ticked boxes

## Workflow follow-up

- Open the pull request with a `feat` title, the judge cost from task 4.4 and the five judge runs from task 4.3
- After merge, confirm the dev deploy answers a knowledge base question and its trace shows the search tool call
- Archive the change after review, which writes `openspec/specs/document-retrieval/spec.md` and `openspec/specs/retrieval-index/spec.md`
