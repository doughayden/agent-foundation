"""Semantic search index over the knowledge base shipped in this package.

The corpus is embedded ahead of time by ``uv run build-index``, which writes the
index and its fingerprint next to the corpus; both are committed. At runtime only
the query is embedded, so importing this module needs no network or credentials.
"""

import hashlib
import json
import re
import sys
from functools import cache
from pathlib import Path
from typing import Any

from dotenv import find_dotenv, load_dotenv
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter

KNOWLEDGE_BASE_DIR = Path(__file__).parent / "knowledge_base"
INDEX_FILE = KNOWLEDGE_BASE_DIR / "index.json"
FINGERPRINT_FILE = KNOWLEDGE_BASE_DIR / "index.meta.json"
# The index only matches the model and size that built it, so these are constants,
# never settings: changing either means running `uv run build-index`
EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSIONS = 256
MAX_RESULTS = 3

TITLE_KEY = "title"
SECTION_KEY = "section"
SOURCE_KEY = "source"
REBUILD_HINT = "Run `uv run build-index` to rebuild the knowledge base index."

_SPLITTER = MarkdownHeaderTextSplitter(
    headers_to_split_on=[("#", TITLE_KEY), ("##", SECTION_KEY)], strip_headers=True
)


def corpus_files(corpus_dir: Path = KNOWLEDGE_BASE_DIR) -> list[Path]:
    """Markdown documents in the corpus, sorted by name."""
    return sorted(corpus_dir.glob("*.md"))


def load_chunks(corpus_dir: Path = KNOWLEDGE_BASE_DIR) -> list[Document]:
    """Split every corpus document into one chunk per ``##`` section.

    Text before a document's first ``##`` heading is dropped. Each chunk's id
    combines its file stem and heading, so rebuilding an unchanged corpus keeps
    the same ids.

    Raises:
        ValueError: If a section has no ``#`` document title above it, or a
            ``##`` heading repeats within one document, since either would
            break result titles or let one section overwrite another.
    """
    chunks: list[Document] = []
    seen_ids: set[str] = set()
    for path in corpus_files(corpus_dir):
        for chunk in _SPLITTER.split_text(path.read_text()):
            if SECTION_KEY not in chunk.metadata:
                continue
            section = chunk.metadata[SECTION_KEY]
            if TITLE_KEY not in chunk.metadata:
                msg = f"{path.name}: section '{section}' has no '#' title above it"
                raise ValueError(msg)
            chunk_id = f"{path.stem}#{section}"
            if chunk_id in seen_ids:
                msg = f"{path.name}: section heading '{section}' appears twice"
                raise ValueError(msg)
            seen_ids.add(chunk_id)
            chunk.metadata[SOURCE_KEY] = path.name
            chunk.id = chunk_id
            chunks.append(chunk)
    return chunks


def section_url(source: str, section: str) -> str:
    """Identify a section by its file name and a slug of its heading."""
    slug = re.sub(r"[^a-z0-9]+", "-", section.lower()).strip("-")
    return f"{source}#{slug}"


def result_of(document: Document) -> dict[str, str]:
    """Project an indexed chunk onto a search result: title, url and content."""
    title = document.metadata[TITLE_KEY]
    section = document.metadata[SECTION_KEY]
    return {
        "title": f"{title}: {section}",
        "url": section_url(document.metadata[SOURCE_KEY], section),
        "content": document.page_content,
    }


def fingerprint(
    corpus_dir: Path = KNOWLEDGE_BASE_DIR,
    model: str = EMBEDDING_MODEL,
    dimensions: int = EMBEDDING_DIMENSIONS,
) -> dict[str, Any]:
    """The inputs an index depends on: the corpus contents, model and vector size."""
    digest = hashlib.sha256()
    for path in corpus_files(corpus_dir):
        digest.update(path.name.encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    return {
        "corpus_sha256": digest.hexdigest(),
        "embedding_model": model,
        "embedding_dimensions": dimensions,
    }


@cache
def default_embeddings() -> Embeddings:
    """Build the Vertex AI embeddings client on first use.

    ``vertexai=True`` is explicit because the class detects the backend only from
    the deprecated ``GOOGLE_GENAI_USE_VERTEXAI``; project and location come from
    ``GOOGLE_CLOUD_PROJECT`` and ``GOOGLE_CLOUD_LOCATION``.
    """
    return GoogleGenerativeAIEmbeddings(
        model=EMBEDDING_MODEL,
        output_dimensionality=EMBEDDING_DIMENSIONS,
        vertexai=True,
    )


@cache
def load_index() -> InMemoryVectorStore:
    """Read the committed index once per process.

    Raises:
        ValueError: If the index was built with another model or vector size.
        OSError: If the index or fingerprint file cannot be read.
    """
    recorded = json.loads(FINGERPRINT_FILE.read_text())
    if (recorded["embedding_model"], recorded["embedding_dimensions"]) != (
        EMBEDDING_MODEL,
        EMBEDDING_DIMENSIONS,
    ):
        msg = (
            f"Index built with {recorded['embedding_model']} at "
            f"{recorded['embedding_dimensions']} dimensions, but searches use "
            f"{EMBEDDING_MODEL} at {EMBEDDING_DIMENSIONS}. {REBUILD_HINT}"
        )
        raise ValueError(msg)
    return InMemoryVectorStore.load(str(INDEX_FILE), embedding=default_embeddings())


def write_index(
    embeddings: Embeddings,
    corpus_dir: Path = KNOWLEDGE_BASE_DIR,
    index_file: Path = INDEX_FILE,
    fingerprint_file: Path = FINGERPRINT_FILE,
) -> int:
    """Embed the corpus and write the index and its fingerprint.

    Every chunk is embedded before either file is written, so a failed build
    leaves the existing files untouched.

    Returns:
        The number of chunks indexed.
    """
    chunks = load_chunks(corpus_dir)
    store = InMemoryVectorStore(embedding=embeddings)
    store.add_documents(chunks)
    store.dump(str(index_file))
    # dump() writes no final newline; add one so the end-of-file hook leaves it
    with index_file.open("a") as handle:
        handle.write("\n")
    record = fingerprint(corpus_dir) | {"chunk_count": len(chunks)}
    fingerprint_file.write_text(json.dumps(record, indent=2) + "\n")
    return len(chunks)


def build_index() -> None:
    """Entry point for ``uv run build-index``."""
    load_dotenv(find_dotenv(usecwd=True))
    try:
        count = write_index(
            default_embeddings(), KNOWLEDGE_BASE_DIR, INDEX_FILE, FINGERPRINT_FILE
        )
    except Exception as error:
        print(f"❌ Index build failed: {error}", file=sys.stderr)
        sys.exit(1)
    print(f"✅ Indexed {count} sections into {INDEX_FILE}")
