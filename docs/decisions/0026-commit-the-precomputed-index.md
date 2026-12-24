---
status: accepted
date: 2026-12-20
---

# 0026: Commit the precomputed knowledge base index, guarded by a fingerprint test

Where the embedded corpus comes from at runtime, and how it stays in step with the corpus.

## Context

Decided in #239, 2026-12-20, with the retriever in [0025](0025-retrieve-from-an-in-repo-index-with-langchain.md).

The corpus has to be embedded before anything can search it. The agent runs in three places that all need the same vectors: the local server, the eval lane, and the Cloud Run image. Embedding needs Vertex AI credentials. The image build has none, and Cloud Run instances start cold.

`InMemoryVectorStore` serializes to JSON with `dump()` and reads it back with `load()`, which deserializes only `Document` objects. Google's [adk-recipes](https://github.com/google/adk-recipes) `genmedia-for-commerce` recipe commits precomputed embeddings and embeds each query live.

## Options

### Embed the corpus during the Docker build

- Good, because the repository holds no generated file
- Bad, because the image build would need Vertex AI credentials
- Bad, because the eval lane and local server would still need their own build

### Embed on first use into a gitignored cache

- Good, because the repository holds no generated file
- Bad, because every Cloud Run cold start re-embeds the corpus, on the request path

### Commit the index, rebuilt by a command and checked by a test

- Good, because the image, the eval lane and the local server read the same file with no build step
- Good, because only the query is embedded at runtime
- Neutral, because the file follows the `uv.lock` pattern: a tool writes it, a check enforces it, nobody edits it
- Bad, because a rebuild produces a large, noisy diff

## Decision

Chosen option: "Commit the index, rebuilt by a command and checked by a test", because it keeps every runtime off the embedding path for the corpus and needs no credentials outside a developer's rebuild.

- `uv run build-index` writes `index.json` and `index.meta.json` into the package next to the corpus, only after every chunk is embedded
- `index.meta.json` records a SHA-256 of the corpus files, the embedding model, the vector size and the chunk count
- A unit test fails when the corpus, `EMBEDDING_MODEL` or `EMBEDDING_DIMENSIONS` no longer match it, naming `uv run build-index` as the fix; the search refuses an index built with another model or size
- `.gitattributes` marks the index `linguist-generated`, so pull request diffs collapse it
- Vectors use 256 dimensions, which keeps the index small enough for the large-file hook at the shipped corpus size

## Consequences

- Good, because a fresh clone, the eval lane and the image search without building anything
- Good, because CI catches a corpus edit committed without a rebuild
- Bad, because changing the corpus needs Vertex AI credentials to rebuild before the change can merge
- Bad, because a much larger corpus outgrows a committed JSON index and the large-file hook; at that size, move to a managed store

## Sources

- #239: issue and design
- `src/agent_foundation/retrieval.py` (`build_index`, `fingerprint`, `load_index`), `tests/unit/test_retrieval.py` (`TestCommittedIndex`)
- `InMemoryVectorStore.dump` and `InMemoryVectorStore.load` in `langchain_core/vectorstores/in_memory.py`
- [adk-recipes](https://github.com/google/adk-recipes): `core/python/genmedia-for-commerce`

← [Back to Decisions](README.md) | [Documentation](../README.md)
