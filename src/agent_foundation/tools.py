"""Custom tools for the LLM agent.

Tools return a ``status`` of ``success`` or ``error`` instead of raising, so the
model sees a failure and can retry or answer without the tool.
"""

import logging
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from google.adk.tools.tool_context import ToolContext

from . import retrieval

logger = logging.getLogger(__name__)

DEFAULT_TIMEZONE_NAME = "UTC"
SUCCESS_STATUS = "success"
ERROR_STATUS = "error"
SUCCESS_CODE = "current_time_retrieved"
INVALID_TIMEZONE_CODE = "invalid_timezone"
SEARCH_SUCCESS_CODE = "search_completed"
EMPTY_QUERY_CODE = "empty_query"
INDEX_UNAVAILABLE_CODE = "index_unavailable"
SEARCH_FAILED_CODE = "search_failed"
# Fixed messages: exception text can name projects and accounts, so it stays in logs
SEARCH_FAILED_MESSAGE = "The knowledge base search failed. Try again."
INDEX_UNAVAILABLE_MESSAGE = "The knowledge base index is unavailable."


def _search_error(code: str, message: str) -> dict[str, Any]:
    return {"status": ERROR_STATUS, "code": code, "message": message}


async def search_knowledge_base(query: str) -> dict[str, Any]:
    """Search the Fernhollow Outfitters employee handbook.

    The handbook covers travel and expenses, time off, gear and equipment, and
    company history. Search before answering any question about the company.

    Args:
        query: What to look for, written as a short question or phrase.

    Returns:
        A dictionary with ``status``. On success, ``results`` lists the most
        relevant handbook sections, most relevant first, each with ``title``,
        ``url`` and ``content``. On error, ``code`` and ``message`` say why.
    """
    if not query.strip():
        return _search_error(
            EMPTY_QUERY_CODE, "The search query is empty. Provide a question."
        )

    try:
        vector = await retrieval.default_embeddings().aembed_query(query)
    except Exception:
        logger.exception("Knowledge base search failed")
        return _search_error(SEARCH_FAILED_CODE, SEARCH_FAILED_MESSAGE)

    try:
        store = retrieval.load_index()
    except Exception:
        logger.exception("Knowledge base index unavailable")
        return _search_error(INDEX_UNAVAILABLE_CODE, INDEX_UNAVAILABLE_MESSAGE)

    try:
        documents = store.similarity_search_by_vector(vector, k=retrieval.MAX_RESULTS)
    except Exception:
        logger.exception("Knowledge base search failed")
        return _search_error(SEARCH_FAILED_CODE, SEARCH_FAILED_MESSAGE)

    results = [
        {
            "title": (
                f"{document.metadata[retrieval.TITLE_KEY]}: "
                f"{document.metadata[retrieval.SECTION_KEY]}"
            ),
            "url": retrieval.section_url(
                document.metadata[retrieval.SOURCE_KEY],
                document.metadata[retrieval.SECTION_KEY],
            ),
            "content": document.page_content,
        }
        for document in documents
    ]
    return {
        "status": SUCCESS_STATUS,
        "code": SEARCH_SUCCESS_CODE,
        "message": f"Found {len(results)} handbook sections.",
        "results": results,
    }


def get_current_time(
    tool_context: ToolContext,
    timezone_name: str = DEFAULT_TIMEZONE_NAME,
) -> dict[str, Any]:
    """Return the current time for a requested timezone.

    Args:
        timezone_name: IANA timezone name such as ``UTC`` or
            ``America/New_York``.

    Returns:
        A dictionary describing either the current time lookup result or the
        validation error for an unsupported timezone. ``timezone_abbreviation``
        is ``None`` for the many zones that have no customary abbreviation;
        name the UTC offset in that case rather than supplying one.
    """
    # tool_context: ToolContext injected by ADK for session state access.
    # Not included in the docstring to avoid confusing the LlmAgent.
    normalized_timezone_name = timezone_name.strip() or DEFAULT_TIMEZONE_NAME

    try:
        timezone = ZoneInfo(normalized_timezone_name)
    except ZoneInfoNotFoundError:
        error_message = (
            f"Unsupported timezone '{normalized_timezone_name}'. "
            "Use an IANA timezone name such as 'UTC' or "
            "'America/New_York'."
        )
        return {
            "status": ERROR_STATUS,
            "code": INVALID_TIMEZONE_CODE,
            "message": error_message,
            "requested_timezone": normalized_timezone_name,
        }

    current_time = datetime.now(timezone)
    utc_offset = current_time.strftime("%z")
    formatted_utc_offset = f"{utc_offset[:3]}:{utc_offset[3:]}"
    utc_time = current_time.astimezone(UTC)

    # tzdata reports a numeric offset for zones with no customary abbreviation
    abbreviation = current_time.strftime("%Z")
    timezone_abbreviation = abbreviation if abbreviation.isalpha() else None

    message = f"Retrieved current time for {normalized_timezone_name}."
    return {
        "status": SUCCESS_STATUS,
        "code": SUCCESS_CODE,
        "message": message,
        "timezone_name": normalized_timezone_name,
        "timezone_abbreviation": timezone_abbreviation,
        "current_time": current_time.isoformat(timespec="seconds"),
        "current_date": current_time.date().isoformat(),
        "day_of_week": current_time.strftime("%A"),
        "utc_offset": formatted_utc_offset,
        "utc_time": utc_time.isoformat(timespec="seconds"),
    }
