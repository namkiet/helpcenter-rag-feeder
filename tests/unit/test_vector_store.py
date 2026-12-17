"""Unit tests for src/vector_store.py (with mocked Gemini API client)."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from src.markdown_converter import save_markdown
from src.scraper import Article
from src.vector_store import (
    SYSTEM_PROMPT,
    ask_assistant,
    estimate_chunks,
    get_or_create_store,
    sync_articles_to_store,
    with_retry,
)

pytestmark = pytest.mark.unit


def test_estimate_chunks_boundaries():
    short = "hello " * 50
    long = "word " * 800
    assert estimate_chunks(short) == 1
    assert estimate_chunks(long) >= 2
    assert estimate_chunks("") == 0


def test_with_retry_recovers_from_429():
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        return "ok"

    with patch("src.vector_store.time.sleep"):
        assert with_retry(flaky, max_retries=3, base_delay=0.01) == "ok"
    assert calls["n"] == 3


def test_with_retry_recovers_from_disconnect():
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("Server disconnected without sending a response.")
        return "ok"

    with patch("src.vector_store.time.sleep"):
        assert with_retry(flaky, max_retries=2, base_delay=0.01) == "ok"
    assert calls["n"] == 2


def test_with_retry_does_not_retry_non_transient_error():
    def bad():
        raise ValueError("400 invalid argument")

    with pytest.raises(ValueError):
        with_retry(bad, max_retries=3, base_delay=0.01)


def test_get_or_create_store_reuses_matching_display_name():
    mock_client = MagicMock()
    mock_client.file_search_stores.list.return_value = [
        SimpleNamespace(name="fileSearchStores/existing123", display_name="optibot-knowledge-base")
    ]
    store = get_or_create_store(mock_client, None, "optibot-knowledge-base")
    assert store == "fileSearchStores/existing123"
    mock_client.file_search_stores.create.assert_not_called()


def test_sync_articles_delta_added_updated_skipped_and_failed(tmp_path: Path):
    a_new = Article(10, "10-new", "New", "https://example.com/10", "2026-01-01", "<p>New body</p>")
    a_upd = Article(20, "20-upd", "Updated", "https://example.com/20", "2026-01-02", "<p>Changed body</p>")
    a_skip = Article(30, "30-skip", "Skipped", "https://example.com/30", "2026-01-01", "<p>Same body</p>")
    a_fail = Article(40, "40-fail", "Fail", "https://example.com/40", "2026-01-01", "<p>Fail body</p>")

    items = []
    for art in (a_new, a_upd, a_skip, a_fail):
        p, h = save_markdown(art, tmp_path)
        items.append((art, p, h))

    skip_hash = items[2][2]
    existing_docs = [
        SimpleNamespace(
            name="fileSearchStores/s1/documents/d20",
            display_name="20-upd.md",
            custom_metadata=[
                SimpleNamespace(key="article_id", string_value="20", numeric_value=None),
                SimpleNamespace(key="content_hash", string_value="old-hash", numeric_value=None),
                SimpleNamespace(key="updated_at", string_value="2025-12-01", numeric_value=None),
            ],
        ),
        SimpleNamespace(
            name="fileSearchStores/s1/documents/d30",
            display_name="30-skip.md",
            custom_metadata=[
                SimpleNamespace(key="article_id", string_value="30", numeric_value=None),
                SimpleNamespace(key="content_hash", string_value=skip_hash, numeric_value=None),
                SimpleNamespace(key="updated_at", string_value="2026-01-01", numeric_value=None),
            ],
        ),
    ]

    mock_client = MagicMock()
    mock_client.file_search_stores.documents.list.return_value = existing_docs
    mock_client.file_search_stores.upload_to_file_search_store.side_effect = [
        SimpleNamespace(done=True, error=None),
        SimpleNamespace(done=True, error=None),
        ValueError("400 bad document"),
    ]

    stats = sync_articles_to_store(mock_client, "fileSearchStores/s1", items, dry_run=False)

    assert stats.added == 1
    assert stats.updated == 1
    assert stats.skipped == 1
    assert stats.failed == 1
    assert stats.files_embedded == 2
    mock_client.file_search_stores.documents.delete.assert_called_once_with(
        name="fileSearchStores/s1/documents/d20",
        config={"force": True},
    )


def test_ask_assistant_passes_system_prompt_and_file_search_tool():
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(text="Answer\nArticle URL: https://example.com")

    reply = ask_assistant(mock_client, "fileSearchStores/s1", "How to add YouTube?", model="gemini-3.5-flash")

    assert "Article URL:" in reply
    _, kwargs = mock_client.models.generate_content.call_args
    assert kwargs["model"] == "gemini-3.5-flash"
    assert kwargs["config"].system_instruction == SYSTEM_PROMPT
    assert kwargs["config"].tools[0].file_search.file_search_store_names == ["fileSearchStores/s1"]
