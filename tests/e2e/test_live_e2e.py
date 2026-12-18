"""Live E2E tests against real Zendesk & Gemini APIs (enabled when RUN_E2E=1)."""

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

import main as cli
from src.scraper import fetch_articles

load_dotenv()

RUN_E2E = os.getenv("RUN_E2E") == "1"
HAS_KEY = bool(os.getenv("GEMINI_API_KEY"))

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(not RUN_E2E, reason="Set RUN_E2E=1 to run live E2E tests"),
]


def test_live_zendesk_scrape():
    articles = fetch_articles(limit=2)
    assert len(articles) == 2
    assert all(a.html_url.startswith("https://support.optisigns.com/") for a in articles)


@pytest.mark.skipif(not HAS_KEY, reason="GEMINI_API_KEY is required for live Gemini E2E test")
def test_live_gemini_sync_and_ask(tmp_path: Path, capsys):
    out_dir = tmp_path / "articles"
    history_file = tmp_path / "history.json"

    assert cli.main(["--limit", "2", "--output-dir", str(out_dir), "--history-file", str(history_file)]) == 0
    assert cli.main(["--ask", "How do I use Trash to restore deleted content?"]) == 0

    out = capsys.readouterr().out
    # SYSTEM_PROMPT is kept verbatim per spec; the model occasionally formats citations
    # as Markdown links instead of literal "Article URL:", so verify a real article URL.
    assert "https://support.optisigns.com/" in out
