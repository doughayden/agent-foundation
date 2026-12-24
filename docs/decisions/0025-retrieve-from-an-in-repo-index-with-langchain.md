---
status: accepted
date: 2026-12-20
---

# 0025: Retrieve from an in-repo index built with LangChain, not Vertex AI Search

How the example agent searches documents, and why it ships its own small retriever instead of a managed search service.

## Context

Decided in #239, 2026-12-20.

The agent's only substantive tool returned the current time, so no eval case had a fixed correct answer: `final_response_match_v2` scored exactly 0.5 on every run and was removed in #213, and `hallucinations_v1` had only a timestamp to check answers against. A retrieval tool over a fixed corpus gives eval cases answers that can be written down.

Findings from the installed ADK source (2.15.1 through 2.17.1):

- `VertexAiSearchTool` used as a built-in tool runs on the server and leaves only grounding metadata in the session, with no function call or response, so `tool_trajectory_avg_score` and `rubric_based_tool_use_quality_v1` cannot see the search. It is Gemini-only and raises `ValueError` for other models.
- With `bypass_multi_tools_limit=True`, `LlmAgent.canonical_tools()` swaps it for `DiscoveryEngineSearchTool`, an ordinary function tool. That path is visible to the evals but still needs a deployed data store before `uv run server` or the eval lane can run.
- ADK's `FilesRetrieval` (LlamaIndex) builds its vector index inside the constructor, so every import of the agent calls the embedding API, and it returns the top chunk as a bare string.

The template's local path runs the agent before any cloud resource exists, and the eval lane needs only model credentials.

## Options

### Vertex AI Search through `VertexAiSearchTool`

- Good, because it's ADK's first-class search integration and a managed service
- Bad, because the built-in path hides the search from the eval metrics and works only with Gemini
- Bad, because both paths need a deployed data store, its document import and its search tier costs before local development or the eval lane works

### ADK's `FilesRetrieval`

- Good, because it ships with ADK and searches local files
- Bad, because it embeds the whole corpus on every import of the agent and returns a bare string with no source

### Keyword lookup over the corpus

- Good, because it adds no dependency and no embedding call
- Bad, because it demonstrates a retrieval pattern nobody ships

### LangChain splitter, embeddings and in-memory vector store over a committed index

- Good, because the search is a plain function call the eval metrics and any function-calling model see
- Good, because `MarkdownHeaderTextSplitter`, `GoogleGenerativeAIEmbeddings` and `InMemoryVectorStore` are the retrieval parts most developers already recognize
- Neutral, because each search makes one Vertex AI embedding call, with the credentials model calls already need
- Bad, because it adds three runtime dependencies

## Decision

Chosen option: "LangChain splitter, embeddings and in-memory vector store over a committed index", because it gives the evals a visible, deterministic retrieval path with no deployed resource and uses the abstractions consumers already know.

- `search_knowledge_base` in `tools.py` searches a Markdown corpus in the package, one chunk per `##` section
- Results use `DiscoveryEngineSearchTool`'s shape (`status`, then `results` with `title`, `url` and `content`), so Vertex AI Search is a drop-in replacement
- Failures return an error status to the model instead of raising
- The embeddings client passes `vertexai=True`, since the class detects the backend only from the deprecated `GOOGLE_GENAI_USE_VERTEXAI`
- How the index is built and kept current: [0026](0026-commit-the-precomputed-index.md)

## Consequences

- Good, because `final_response_match_v2` and `hallucinations_v1` score answers against fixed, retrieved text
- Good, because the agent imports and the unit lane runs with no network or credentials
- Good, because swapping the model keeps search working
- Bad, because the in-memory store and small corpus are not a production retrieval stack; consumers with real document sets replace the backend
- Bad, because `langchain-core` brings `langsmith` with it, which stays silent unless tracing is turned on

## Sources

- #239: issue and design
- #213: removal of `final_response_match_v2`
- `src/agent_foundation/retrieval.py`, `src/agent_foundation/tools.py`
- ADK source: `google/adk/tools/vertex_ai_search_tool.py`, `google/adk/tools/discovery_engine_search_tool.py`, `LlmAgent.canonical_tools()` in `google/adk/agents/llm_agent.py`, `google/adk/tools/retrieval/files_retrieval.py`
- [LangChain: Google provider](https://docs.langchain.com/oss/python/integrations/providers/google)
- [ADK: Evaluation criteria](https://adk.dev/evaluate/criteria/)

← [Back to Decisions](README.md) | [Documentation](../README.md)
