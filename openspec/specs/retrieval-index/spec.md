# retrieval-index Specification

## Purpose

Keeps the corpus's precomputed search index in version control and in step with the corpus and the embedding model, so the agent and the eval lane never embed the corpus at runtime and never search a stale index.

## Requirements

### Requirement: One command rebuilds the index
`uv run build-index` SHALL split every Markdown document in the corpus into one chunk per `##` section, embed each chunk with the configured embedding model and vector size, and write the index file and its fingerprint into the package next to the corpus.

#### Scenario: Rebuild after a corpus edit
- **WHEN** a developer edits a corpus document and runs `uv run build-index` with Vertex AI credentials
- **THEN** the index file and fingerprint are rewritten, and the index holds one entry per `##` section across the corpus

#### Scenario: Each chunk is a citable section
- **WHEN** the index is built
- **THEN** every entry records its source document and section heading, and its stable id combines the two, so rebuilding an unchanged corpus produces the same ids

#### Scenario: Build without credentials
- **WHEN** `uv run build-index` runs without usable Google credentials
- **THEN** it exits non-zero with an error naming the credential problem, and leaves the existing index and fingerprint unchanged

### Requirement: The index is committed and shipped with the package
The index file and fingerprint SHALL be committed to the repository inside the package, so the Docker image, the local server and the eval lane all use the same index without building it.

#### Scenario: Fresh clone searches without building
- **WHEN** a developer clones the repository and runs the server with Vertex AI credentials
- **THEN** the search tool answers from the committed index without `uv run build-index` having run

#### Scenario: Image carries the index
- **WHEN** the Docker image is built from the repository
- **THEN** the image contains the corpus, the index file and the fingerprint

### Requirement: A stale index fails the unit lane
The fingerprint SHALL record a hash of the corpus contents, the embedding model name and the vector size. A unit test SHALL recompute the hash from the corpus and the configured model and size, and fail when any of them differs from the committed fingerprint, naming `uv run build-index` as the fix.

#### Scenario: Corpus edited without rebuild
- **WHEN** a corpus document changes and the index is not rebuilt
- **THEN** the unit lane fails with a message telling the developer to run `uv run build-index`

#### Scenario: Embedding model changed without rebuild
- **WHEN** the configured embedding model or vector size changes and the index is not rebuilt
- **THEN** the unit lane fails with the same message

#### Scenario: Index in step
- **WHEN** the corpus, model and vector size all match the committed fingerprint
- **THEN** the fingerprint test passes with no network access
