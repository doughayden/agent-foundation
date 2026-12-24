"""Unit tests for the knowledge base index: chunking, fingerprint, build and load."""

import json
import os
import subprocess
import sys

import pytest
from langchain_core.vectorstores import InMemoryVectorStore

from agent_foundation import retrieval


class TestLoadChunks:
    """Splitting the corpus into citable sections."""

    def test_load_chunks_returns_one_chunk_per_section(self, create_corpus) -> None:
        chunks = retrieval.load_chunks(create_corpus())

        assert [chunk.id for chunk in chunks] == [
            "handbook#Meal allowance",
            "handbook#Lodging limits",
            "history#Founding",
            "history#Growth",
        ]

    def test_load_chunks_records_title_section_and_source(self, create_corpus) -> None:
        chunk = retrieval.load_chunks(create_corpus())[0]

        assert chunk.metadata == {
            retrieval.TITLE_KEY: "Sample handbook",
            retrieval.SECTION_KEY: "Meal allowance",
            retrieval.SOURCE_KEY: "handbook.md",
        }
        assert chunk.page_content == "The meal allowance is 68 US dollars per day."

    def test_load_chunks_drops_text_before_first_section(self, create_corpus) -> None:
        chunks = retrieval.load_chunks(create_corpus())

        assert not any("dropped" in chunk.page_content for chunk in chunks)

    def test_load_chunks_ids_stable_across_builds(self, create_corpus) -> None:
        corpus_dir = create_corpus()

        first = [chunk.id for chunk in retrieval.load_chunks(corpus_dir)]
        second = [chunk.id for chunk in retrieval.load_chunks(corpus_dir)]

        assert first == second

    def test_load_chunks_rejects_section_without_title(self, create_corpus) -> None:
        corpus_dir = create_corpus({"faq.md": "## Returns\n\nThirty days.\n"})

        with pytest.raises(ValueError, match="faq.md: section 'Returns' has no '#'"):
            retrieval.load_chunks(corpus_dir)

    def test_load_chunks_rejects_repeated_heading(self, create_corpus) -> None:
        corpus_dir = create_corpus(
            {
                "time-off.md": (
                    "# Full-time\n\n## Eligibility\n\nAll.\n\n"
                    "# Part-time\n\n## Eligibility\n\nSome.\n"
                )
            }
        )

        with pytest.raises(ValueError, match="'Eligibility' appears twice"):
            retrieval.load_chunks(corpus_dir)


class TestSectionUrl:
    """Section URLs combine the file name and a heading slug."""

    def test_section_url_slugifies_heading(self) -> None:
        assert (
            retrieval.section_url("time-off.md", "Trail days & leave!")
            == "time-off.md#trail-days-leave"
        )


class TestResultOf:
    """Search results carry a chunk's title, URL and text."""

    def test_result_of_loaded_chunk_returns_title_url_and_content(
        self, create_corpus
    ) -> None:
        chunk = retrieval.load_chunks(create_corpus())[0]

        assert retrieval.result_of(chunk) == {
            "title": "Sample handbook: Meal allowance",
            "url": "handbook.md#meal-allowance",
            "content": "The meal allowance is 68 US dollars per day.",
        }


class TestFingerprint:
    """The fingerprint changes with any input the index depends on."""

    def test_fingerprint_stable_for_unchanged_inputs(self, create_corpus) -> None:
        corpus_dir = create_corpus()

        assert retrieval.fingerprint(corpus_dir) == retrieval.fingerprint(corpus_dir)

    def test_fingerprint_changes_with_corpus_text(self, create_corpus) -> None:
        corpus_dir = create_corpus()
        before = retrieval.fingerprint(corpus_dir)

        (corpus_dir / "history.md").write_text("# History\n\n## Founding\n\n2010.\n")

        assert retrieval.fingerprint(corpus_dir) != before

    @pytest.mark.parametrize(
        ("model", "dimensions"),
        [("text-embedding-005", retrieval.EMBEDDING_DIMENSIONS), (None, 768)],
    )
    def test_fingerprint_changes_with_model_or_size(
        self, create_corpus, model, dimensions
    ) -> None:
        corpus_dir = create_corpus()

        changed = retrieval.fingerprint(
            corpus_dir, model or retrieval.EMBEDDING_MODEL, dimensions
        )

        assert changed != retrieval.fingerprint(corpus_dir)


class TestWriteIndex:
    """Building and writing the index files."""

    def test_write_index_writes_loadable_index_and_fingerprint(
        self, create_corpus, fake_embeddings
    ) -> None:
        corpus_dir = create_corpus()
        index_file = corpus_dir / "index.json"
        fingerprint_file = corpus_dir / "index.meta.json"

        count = retrieval.write_index(
            fake_embeddings, corpus_dir, index_file, fingerprint_file
        )

        store = InMemoryVectorStore.load(str(index_file), embedding=fake_embeddings)
        assert count == len(store.store) == 4
        assert json.loads(fingerprint_file.read_text()) == retrieval.fingerprint(
            corpus_dir
        ) | {"chunk_count": 4}

    def test_write_index_ends_files_with_one_newline(
        self, create_corpus, fake_embeddings
    ) -> None:
        corpus_dir = create_corpus()
        index_file = corpus_dir / "index.json"
        fingerprint_file = corpus_dir / "index.meta.json"

        retrieval.write_index(fake_embeddings, corpus_dir, index_file, fingerprint_file)

        for path in (index_file, fingerprint_file):
            text = path.read_text()
            assert text.endswith("\n")
            assert not text.endswith("\n\n")

    def test_write_index_failure_leaves_files_untouched(
        self, create_corpus, failing_embeddings
    ) -> None:
        corpus_dir = create_corpus()
        index_file = corpus_dir / "index.json"
        fingerprint_file = corpus_dir / "index.meta.json"
        index_file.write_text("previous index\n")
        fingerprint_file.write_text("previous fingerprint\n")

        with pytest.raises(RuntimeError, match="credentials"):
            retrieval.write_index(
                failing_embeddings, corpus_dir, index_file, fingerprint_file
            )

        assert index_file.read_text() == "previous index\n"
        assert fingerprint_file.read_text() == "previous fingerprint\n"


class TestBuildIndex:
    """The `uv run build-index` entry point."""

    def test_build_index_rebuilds_after_corpus_edit(
        self, mocker, isolated_knowledge_base, capsys
    ) -> None:
        mocker.patch.object(retrieval, "load_dotenv")
        (isolated_knowledge_base / "extra.md").write_text("# Extra\n\n## New\n\nNew.\n")

        retrieval.build_index()

        recorded = json.loads((isolated_knowledge_base / "index.meta.json").read_text())
        assert recorded["chunk_count"] == 5
        assert recorded == retrieval.fingerprint(isolated_knowledge_base) | {
            "chunk_count": 5
        }
        assert "Indexed 5 sections" in capsys.readouterr().out

    def test_build_index_without_credentials_exits_nonzero(
        self, mocker, isolated_knowledge_base, failing_embeddings, capsys
    ) -> None:
        mocker.patch.object(retrieval, "load_dotenv")
        mocker.patch.object(
            retrieval, "default_embeddings", return_value=failing_embeddings
        )
        index_file = isolated_knowledge_base / "index.json"
        before = index_file.read_bytes()

        with pytest.raises(SystemExit) as exit_info:
            retrieval.build_index()

        assert exit_info.value.code == 1
        assert "credentials" in capsys.readouterr().err
        assert index_file.read_bytes() == before


class TestDefaultEmbeddings:
    """The embeddings client targets Vertex AI with the index's model and size."""

    def test_default_embeddings_uses_vertex_ai_model_and_size(self, mocker) -> None:
        client_class = mocker.patch.object(retrieval, "GoogleGenerativeAIEmbeddings")
        retrieval.default_embeddings.cache_clear()

        try:
            assert retrieval.default_embeddings() is client_class.return_value
            assert retrieval.default_embeddings() is client_class.return_value
        finally:
            retrieval.default_embeddings.cache_clear()

        client_class.assert_called_once_with(
            model=retrieval.EMBEDDING_MODEL,
            output_dimensionality=retrieval.EMBEDDING_DIMENSIONS,
            vertexai=True,
        )


class TestLoadIndex:
    """Loading the committed index."""

    def test_load_index_reads_file_once(self, mocker, isolated_knowledge_base) -> None:
        load = mocker.spy(InMemoryVectorStore, "load")

        first = retrieval.load_index()
        second = retrieval.load_index()

        assert first is second
        assert load.call_count == 1
        assert len(first.store) == 4

    def test_load_index_rejects_other_model(
        self, mocker, isolated_knowledge_base
    ) -> None:
        mocker.patch.object(retrieval, "EMBEDDING_MODEL", "text-embedding-005")

        with pytest.raises(ValueError, match="uv run build-index"):
            retrieval.load_index()


class TestCommittedIndex:
    """The committed index matches the shipped corpus, model and vector size."""

    def test_committed_index_in_step_with_corpus(self) -> None:
        recorded = json.loads(retrieval.FINGERPRINT_FILE.read_text())
        current = retrieval.fingerprint()

        mismatched = sorted(key for key in current if recorded.get(key) != current[key])
        assert not mismatched, (
            f"Knowledge base index is stale ({', '.join(mismatched)} changed). "
            f"{retrieval.REBUILD_HINT}"
        )

    def test_committed_index_holds_every_section(self) -> None:
        recorded = json.loads(retrieval.FINGERPRINT_FILE.read_text())

        assert recorded["chunk_count"] == len(retrieval.load_chunks())


class TestImportIsOffline:
    """Importing the agent reads no index and makes no network call."""

    def test_agent_imports_without_credentials_or_network(self, tmp_path) -> None:
        script = (
            "import socket\n"
            "def deny(*args, **kwargs):\n"
            "    raise OSError('network blocked')\n"
            "socket.socket.connect = deny\n"
            "socket.create_connection = deny\n"
            "import agent_foundation.agent\n"
            "from agent_foundation import retrieval\n"
            "assert retrieval.load_index.cache_info().misses == 0\n"
            "assert retrieval.default_embeddings.cache_info().misses == 0\n"
        )
        environment = {
            "PATH": os.environ["PATH"],
            "HOME": str(tmp_path),
            "GOOGLE_APPLICATION_CREDENTIALS": str(tmp_path / "missing.json"),
        }

        completed = subprocess.run(  # noqa: S603 (fixed interpreter and script)
            [sys.executable, "-c", script],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )

        assert completed.returncode == 0, completed.stderr
