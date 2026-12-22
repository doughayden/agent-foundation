"""Unit tests for custom tools."""

import logging
import re

import pytest
from langchain_core.vectorstores import InMemoryVectorStore

from agent_foundation import retrieval
from agent_foundation.tools import (
    DEFAULT_TIMEZONE_NAME,
    EMPTY_QUERY_CODE,
    ERROR_STATUS,
    INDEX_UNAVAILABLE_CODE,
    INDEX_UNAVAILABLE_MESSAGE,
    INVALID_TIMEZONE_CODE,
    SEARCH_FAILED_CODE,
    SEARCH_FAILED_MESSAGE,
    SEARCH_SUCCESS_CODE,
    SUCCESS_CODE,
    SUCCESS_STATUS,
    get_current_time,
    search_knowledge_base,
)


class TestGetCurrentTime:
    """Tests for the get_current_time function."""

    def test_get_current_time_returns_default_timezone_success(
        self, mock_tool_context
    ) -> None:
        """Test that get_current_time defaults to UTC."""
        result = get_current_time(tool_context=mock_tool_context)

        assert result["status"] == SUCCESS_STATUS
        assert result["code"] == SUCCESS_CODE
        assert result["timezone_name"] == DEFAULT_TIMEZONE_NAME
        assert result["timezone_abbreviation"] == "UTC"
        assert result["utc_offset"] == "+00:00"
        assert result["message"] == "Retrieved current time for UTC."
        assert result["day_of_week"]
        assert result["current_date"]
        assert result["utc_time"]
        assert re.fullmatch(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00",
            result["current_time"],
        )

    def test_get_current_time_uses_requested_timezone(self, mock_tool_context) -> None:
        """Test that get_current_time returns data for a valid timezone."""
        result = get_current_time(
            tool_context=mock_tool_context, timezone_name="America/New_York"
        )

        assert result["status"] == SUCCESS_STATUS
        assert result["code"] == SUCCESS_CODE
        assert result["timezone_name"] == "America/New_York"
        assert result["message"] == "Retrieved current time for America/New_York."
        assert result["utc_offset"] in {"-05:00", "-04:00"}
        # Paired with the offset: whichever side of daylight saving the run lands on,
        # the abbreviation the model would otherwise infer is in the tool result.
        assert result["timezone_abbreviation"] in {"EST", "EDT"}

    def test_get_current_time_returns_no_abbreviation_for_numeric_zone(
        self, mock_tool_context
    ) -> None:
        """Test that a zone tzdata renders numerically reports no abbreviation."""
        result = get_current_time(
            tool_context=mock_tool_context, timezone_name="Asia/Ho_Chi_Minh"
        )

        assert result["status"] == SUCCESS_STATUS
        assert result["utc_offset"] == "+07:00"
        # Passing tzdata's "+07" off as an abbreviation would restate the offset
        assert result["timezone_abbreviation"] is None

    def test_get_current_time_uses_default_timezone_for_blank_input(
        self, mock_tool_context
    ) -> None:
        """Test that blank timezone input falls back to UTC."""
        result = get_current_time(tool_context=mock_tool_context, timezone_name="   ")

        assert result["status"] == SUCCESS_STATUS
        assert result["timezone_name"] == DEFAULT_TIMEZONE_NAME
        assert result["message"] == "Retrieved current time for UTC."

    def test_get_current_time_returns_error_for_invalid_timezone(
        self, mock_tool_context_empty_state
    ) -> None:
        """Test that invalid timezone input returns a clear error response."""
        result = get_current_time(
            tool_context=mock_tool_context_empty_state,
            timezone_name="Mars/Olympus_Mons",
        )

        assert result == {
            "status": ERROR_STATUS,
            "code": INVALID_TIMEZONE_CODE,
            "message": (
                "Unsupported timezone 'Mars/Olympus_Mons'. "
                "Use an IANA timezone name such as 'UTC' or "
                "'America/New_York'."
            ),
            "requested_timezone": "Mars/Olympus_Mons",
        }


class TestSearchKnowledgeBase:
    """Tests for the search_knowledge_base tool."""

    async def test_search_returns_ranked_sections(
        self, isolated_knowledge_base
    ) -> None:
        result = await search_knowledge_base("meal allowance per day")

        assert result["status"] == SUCCESS_STATUS
        assert result["code"] == SEARCH_SUCCESS_CODE
        assert len(result["results"]) == retrieval.MAX_RESULTS
        for item in result["results"]:
            assert item["title"]
            assert item["url"]
            assert item["content"]

    async def test_search_result_names_document_and_section(
        self, isolated_knowledge_base
    ) -> None:
        result = await search_knowledge_base("founding")

        titles = {item["title"] for item in result["results"]}
        urls = {item["url"] for item in result["results"]}
        assert {
            "Sample handbook: Meal allowance",
            "Sample handbook: Lodging limits",
            "Sample history: Founding",
            "Sample history: Growth",
        } >= titles
        assert urls <= {
            "handbook.md#meal-allowance",
            "handbook.md#lodging-limits",
            "history.md#founding",
            "history.md#growth",
        }

    async def test_search_caps_result_count(
        self, mocker, isolated_knowledge_base
    ) -> None:
        mocker.patch.object(retrieval, "MAX_RESULTS", 2)

        result = await search_knowledge_base("company")

        assert len(result["results"]) == 2

    async def test_search_embeds_only_the_query(
        self, mocker, isolated_knowledge_base, fake_embeddings
    ) -> None:
        embed_query = mocker.spy(type(fake_embeddings), "aembed_query")
        embed_documents = mocker.spy(type(fake_embeddings), "embed_documents")

        await search_knowledge_base("hotel limit")

        embed_query.assert_called_once_with(fake_embeddings, "hotel limit")
        embed_documents.assert_not_called()

    @pytest.mark.parametrize("query", ["", "   "])
    async def test_search_empty_query_returns_error_without_embedding(
        self, mocker, isolated_knowledge_base, fake_embeddings, query
    ) -> None:
        embed_query = mocker.spy(type(fake_embeddings), "aembed_query")

        result = await search_knowledge_base(query)

        assert result["status"] == ERROR_STATUS
        assert result["code"] == EMPTY_QUERY_CODE
        embed_query.assert_not_called()

    async def test_search_embedding_failure_returns_error(
        self, mocker, isolated_knowledge_base, failing_embeddings, caplog
    ) -> None:
        mocker.patch.object(
            retrieval, "default_embeddings", return_value=failing_embeddings
        )

        with caplog.at_level(logging.ERROR):
            result = await search_knowledge_base("hotel limit")

        assert result["status"] == ERROR_STATUS
        assert result["code"] == SEARCH_FAILED_CODE
        assert result["message"] == SEARCH_FAILED_MESSAGE
        assert "Knowledge base search failed" in caplog.text
        assert "credentials" in caplog.text

    async def test_search_client_construction_failure_returns_error(
        self, mocker, isolated_knowledge_base, caplog
    ) -> None:
        mocker.patch.object(
            retrieval,
            "default_embeddings",
            side_effect=RuntimeError("Could not find default credentials"),
        )

        with caplog.at_level(logging.ERROR):
            result = await search_knowledge_base("hotel limit")

        assert result["code"] == SEARCH_FAILED_CODE
        assert "Knowledge base search failed" in caplog.text

    async def test_search_missing_index_returns_error(
        self, isolated_knowledge_base, caplog
    ) -> None:
        (isolated_knowledge_base / "index.json").unlink()

        with caplog.at_level(logging.ERROR):
            result = await search_knowledge_base("hotel limit")

        assert result["status"] == ERROR_STATUS
        assert result["code"] == INDEX_UNAVAILABLE_CODE
        assert result["message"] == INDEX_UNAVAILABLE_MESSAGE
        assert "Knowledge base index unavailable" in caplog.text

    async def test_search_unreadable_index_returns_error(
        self, isolated_knowledge_base
    ) -> None:
        (isolated_knowledge_base / "index.json").write_text("not json")

        result = await search_knowledge_base("hotel limit")

        assert result["code"] == INDEX_UNAVAILABLE_CODE

    async def test_search_similarity_failure_returns_error(
        self, mocker, isolated_knowledge_base, caplog
    ) -> None:
        mocker.patch.object(
            InMemoryVectorStore,
            "similarity_search_by_vector",
            side_effect=ImportError("cosine_similarity requires numpy"),
        )

        with caplog.at_level(logging.ERROR):
            result = await search_knowledge_base("hotel limit")

        assert result["code"] == SEARCH_FAILED_CODE
        assert "numpy" in caplog.text
