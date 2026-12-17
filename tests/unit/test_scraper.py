"""Unit tests for src/scraper.py (with mocked HTTP responses)."""

from unittest.mock import MagicMock, patch

import pytest
import requests

from src.scraper import build_slug, fetch_articles

pytestmark = pytest.mark.unit


def test_build_slug_from_url():
    slug = build_slug(
        12345,
        "https://support.optisigns.com/hc/en-us/articles/12345-How-to-Add-YouTube",
        "How to Add YouTube",
    )
    assert slug == "12345-how-to-add-youtube"


def test_build_slug_fallback_to_title_when_url_empty():
    slug = build_slug(99, "", "Getting Started: Step 1!")
    assert slug == "99-getting-started-step-1"


def test_fetch_articles_pagination_and_filtering():
    page1 = {
        "articles": [
            {
                "id": 1,
                "title": "Published One",
                "html_url": "https://support.optisigns.com/hc/en-us/articles/1-published-one",
                "updated_at": "2026-01-01T00:00:00Z",
                "draft": False,
                "body": "<p>Hello</p>",
            },
            {
                "id": 2,
                "title": "Draft Article",
                "html_url": "https://support.optisigns.com/hc/en-us/articles/2-draft",
                "updated_at": "2026-01-01T00:00:00Z",
                "draft": True,
                "body": "<p>Ignore me</p>",
            },
            {
                "id": 4,
                "title": "Empty Body",
                "html_url": "https://support.optisigns.com/hc/en-us/articles/4-empty",
                "updated_at": "2026-01-01T00:00:00Z",
                "draft": False,
                "body": "   ",
            },
        ],
        "next_page": "https://support.optisigns.com/api/v2/help_center/en-us/articles.json?page=2",
    }
    page2 = {
        "articles": [
            {
                "id": 3,
                "title": "Published Two",
                "html_url": "https://support.optisigns.com/hc/en-us/articles/3-published-two",
                "updated_at": "2026-01-02T00:00:00Z",
                "draft": False,
                "body": "<p>World</p>",
            }
        ],
        "next_page": None,
    }

    resp1 = MagicMock()
    resp1.json.return_value = page1
    resp2 = MagicMock()
    resp2.json.return_value = page2

    with patch("src.scraper.requests.Session.get", side_effect=[resp1, resp2]):
        articles = fetch_articles()

    assert [a.id for a in articles] == [1, 3]
    assert articles[0].slug == "1-published-one"


def test_fetch_articles_respects_limit():
    page = {
        "articles": [
            {
                "id": i,
                "title": f"Art {i}",
                "html_url": f"https://example.com/{i}",
                "updated_at": "2026-01-01",
                "draft": False,
                "body": "<p>x</p>",
            }
            for i in range(1, 6)
        ],
        "next_page": "https://example.com/page2",
    }
    resp = MagicMock()
    resp.json.return_value = page

    with patch("src.scraper.requests.Session.get", return_value=resp) as mock_get:
        articles = fetch_articles(limit=2)

    assert len(articles) == 2
    assert mock_get.call_count == 1


def test_fetch_articles_raises_on_http_error():
    resp = MagicMock()
    resp.raise_for_status.side_effect = requests.HTTPError("503 Service Unavailable")

    with patch("src.scraper.requests.Session.get", return_value=resp):
        with pytest.raises(requests.HTTPError):
            fetch_articles()
