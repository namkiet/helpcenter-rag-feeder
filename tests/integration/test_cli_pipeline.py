"""Integration tests for main.py CLI pipeline (mocked external HTTP & Gemini services)."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

import main as cli

pytestmark = pytest.mark.integration


def _mock_zendesk_response():
    resp = MagicMock()
    resp.json.return_value = {
        "articles": [
            {
                "id": 101,
                "title": "How to Add YouTube",
                "html_url": "https://support.optisigns.com/hc/en-us/articles/101-how-to-add-youtube",
                "updated_at": "2026-02-01T00:00:00Z",
                "draft": False,
                "body": "<h2>Steps</h2><p>Open Apps &gt; YouTube.</p>",
            }
        ],
        "next_page": None,
    }
    return resp


def test_cli_dry_run_writes_markdown_and_history(tmp_path: Path):
    out_dir = tmp_path / "articles"
    history_file = tmp_path / "history.json"

    with patch("src.scraper.requests.Session.get", return_value=_mock_zendesk_response()):
        exit_code = cli.main(
            ["--dry-run", "--output-dir", str(out_dir), "--history-file", str(history_file)]
        )

    assert exit_code == 0
    md_files = list(out_dir.glob("*.md"))
    assert len(md_files) == 1
    md_text = md_files[0].read_text(encoding="utf-8")
    assert "Article URL: https://support.optisigns.com/hc/en-us/articles/101-how-to-add-youtube" in md_text

    history = json.loads(history_file.read_text(encoding="utf-8"))
    assert len(history) == 1
    assert history[0]["added"] == 1
    assert history[0]["skipped"] == 0


def test_cli_full_sync_and_ask_with_mocked_gemini(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    out_dir = tmp_path / "articles"
    history_file = tmp_path / "history.json"

    mock_client = MagicMock()
    mock_client.file_search_stores.list.return_value = [
        SimpleNamespace(name="fileSearchStores/test-store", display_name="optibot-knowledge-base")
    ]
    mock_client.file_search_stores.documents.list.return_value = []
    mock_client.file_search_stores.upload_to_file_search_store.return_value = SimpleNamespace(done=True, error=None)
    mock_client.models.generate_content.return_value = SimpleNamespace(
        text="* Go to Apps -> YouTube.\nArticle URL: https://support.optisigns.com/hc/en-us/articles/101-how-to-add-youtube"
    )

    with patch("src.scraper.requests.Session.get", return_value=_mock_zendesk_response()):
        with patch("main.genai.Client", return_value=mock_client):
            assert cli.main(["--output-dir", str(out_dir), "--history-file", str(history_file)]) == 0
            assert cli.main(["--ask", "How do I add a YouTube video?"]) == 0

    captured = capsys.readouterr()
    assert "Article URL:" in captured.out


def test_cli_returns_nonzero_when_api_key_missing(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with patch("main.load_dotenv"):
        assert cli.main(["--ask", "hello"]) == 1
