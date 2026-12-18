"""Clean HTML-to-Markdown conversion for scraped Zendesk articles."""

import hashlib
import re
from pathlib import Path

from bs4 import BeautifulSoup
from markdownify import MarkdownConverter

from src.scraper import Article

NOISE_TAGS = ("script", "style", "noscript", "nav", "header", "footer", "aside")
AD_CLASS_PATTERN = re.compile(
    r"(?<![a-z0-9])(nav|menu|sidebar|banner|promo|ad|ads|cookie|cookies)(?![a-z0-9])",
    re.IGNORECASE,
)


class _CleanMarkdownConverter(MarkdownConverter):
    """Custom MarkdownConverter that preserves fenced code blocks and relative links."""

    def convert_pre(self, el, text, parent_tags):
        code_el = el.find("code")
        lang = ""
        if code_el and code_el.get("class"):
            for cls in code_el.get("class", []):
                if cls.startswith("language-"):
                    lang = cls.removeprefix("language-")
                    break
        raw_code = code_el.get_text() if code_el else el.get_text()
        raw_code = raw_code.strip("\n")
        return f"\n```{lang}\n{raw_code}\n```\n\n"


def clean_html(html: str) -> str:
    """Strip navigation, scripts, styles, and ad/banner elements from article HTML."""
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup.find_all(NOISE_TAGS):
        tag.decompose()

    for el in soup.find_all(True):
        if el.attrs is None:
            continue
        classes = " ".join(el.get("class", [])) if isinstance(el.get("class"), list) else str(el.get("class", ""))
        el_id = str(el.get("id", ""))
        if AD_CLASS_PATTERN.search(classes) or AD_CLASS_PATTERN.search(el_id):
            el.decompose()

    return str(soup)


def html_to_markdown(html: str) -> str:
    """Convert cleaned HTML into normalized Markdown."""
    cleaned = clean_html(html)
    md = _CleanMarkdownConverter(heading_style="ATX", bullets="-").convert(cleaned)
    # Normalize trailing spaces and collapse excessive blank lines
    lines = [line.rstrip() for line in md.splitlines()]
    normalized = "\n".join(lines)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()
    return normalized


def render_article_markdown(article: Article) -> str:
    """Render an Article into a complete Markdown document with citation metadata."""
    body_md = html_to_markdown(article.body_html)
    header = (
        f"# {article.title}\n\n"
        f"Article URL: {article.html_url}\n"
        f"Article ID: {article.id}\n"
        f"Updated At: {article.updated_at}\n\n"
        f"---\n\n"
    )
    return f"{header}{body_md}\n"


def compute_content_hash(content: str) -> str:
    """Compute a deterministic SHA-256 hex digest for Markdown content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def save_markdown(article: Article, output_dir: Path) -> tuple[Path, str]:
    """Convert an Article to Markdown, write `<slug>.md`, and return (path, hash)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    content = render_article_markdown(article)
    content_hash = compute_content_hash(content)
    file_path = output_dir / f"{article.slug}.md"
    file_path.write_text(content, encoding="utf-8")
    return file_path, content_hash
