"""Zendesk Help Center scraper for support.optisigns.com."""

from dataclasses import dataclass
import logging
import re
from typing import Optional
from urllib.parse import urlparse

import requests

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://support.optisigns.com/api/v2/help_center/en-us/articles.json"


@dataclass(frozen=True)
class Article:
    """Normalized article record fetched from Zendesk Help Center API."""

    id: int
    slug: str
    title: str
    html_url: str
    updated_at: str
    body_html: str


def build_slug(article_id: int, html_url: str, title: str) -> str:
    """Build a filesystem-safe, collision-free slug from URL or title."""
    path = urlparse(html_url).path.rstrip("/")
    tail = path.split("/")[-1] if path else ""
    raw = tail or f"{article_id}-{title}"
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw).strip("-").lower()
    if not slug:
        return str(article_id)
    return slug[:120]


def fetch_articles(
    base_url: str = DEFAULT_BASE_URL,
    limit: Optional[int] = None,
    per_page: int = 100,
    timeout: int = 30,
) -> list[Article]:
    """Fetch published articles from the Zendesk Help Center API.

    Args:
        base_url: Zendesk Help Center articles endpoint.
        limit: Optional maximum number of articles to return.
        per_page: Number of articles per API page (max 100 for Zendesk).
        timeout: HTTP request timeout in seconds.

    Returns:
        List of published Article objects with non-empty HTML bodies.
    """
    session = requests.Session()
    session.headers.update({"Accept": "application/json", "User-Agent": "optibot-sync/1.0"})

    articles: list[Article] = []
    next_url: Optional[str] = f"{base_url}?per_page={min(per_page, 100)}"

    while next_url:
        logger.debug("Fetching Zendesk page: %s", next_url)
        resp = session.get(next_url, timeout=timeout)
        resp.raise_for_status()
        payload = resp.json()

        for item in payload.get("articles", []):
            if item.get("draft"):
                continue
            body_html = (item.get("body") or "").strip()
            if not body_html:
                continue

            article_id = int(item["id"])
            title = (item.get("title") or f"Article {article_id}").strip()
            html_url = (item.get("html_url") or "").strip()
            updated_at = (item.get("updated_at") or "").strip()

            articles.append(
                Article(
                    id=article_id,
                    slug=build_slug(article_id, html_url, title),
                    title=title,
                    html_url=html_url,
                    updated_at=updated_at,
                    body_html=body_html,
                )
            )
            if limit is not None and len(articles) >= limit:
                logger.info("Reached scrape limit=%d; stopping pagination.", limit)
                return articles

        next_url = payload.get("next_page")

    logger.info("Fetched %d published articles from Zendesk API.", len(articles))
    return articles
