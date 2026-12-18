"""Unit tests for src/markdown_converter.py."""

from pathlib import Path

import pytest

from src.markdown_converter import (
    compute_content_hash,
    html_to_markdown,
    render_article_markdown,
    save_markdown,
)
from src.scraper import Article

pytestmark = pytest.mark.unit


def test_html_to_markdown_preserves_links_headings_code_and_strips_noise():
    html = """
    <nav>Skip navigation</nav>
    <div class="ad-banner">Buy now!</div>
    <h2>Setup Steps</h2>
    <p>Read <a href="/hc/en-us/articles/999-guide">this guide</a>.</p>
    <pre><code class="language-bash">echo "hello"</code></pre>
    <script>alert("xss")</script>
    """
    md = html_to_markdown(html)
    assert "Skip navigation" not in md
    assert "Buy now!" not in md
    assert "alert(" not in md
    assert "## Setup Steps" in md
    assert "[this guide](/hc/en-us/articles/999-guide)" in md
    assert '```bash\necho "hello"\n```' in md


def test_save_markdown_includes_article_url_and_deterministic_hash(tmp_path: Path):
    article = Article(
        id=42,
        slug="42-youtube-guide",
        title="YouTube Guide",
        html_url="https://support.optisigns.com/hc/en-us/articles/42-youtube-guide",
        updated_at="2026-05-01T12:00:00Z",
        body_html="<p>Step 1: Open Apps.</p>",
    )
    path, digest = save_markdown(article, tmp_path)
    assert path == tmp_path / "42-youtube-guide.md"
    content = path.read_text(encoding="utf-8")
    assert "Article URL: https://support.optisigns.com/hc/en-us/articles/42-youtube-guide" in content
    assert digest == compute_content_hash(render_article_markdown(article))


@pytest.mark.parametrize(
    "attr",
    [
        'class="downloads-section"',
        'class="uploads-list active"',
        'class="leads-table"',
        'class="threads-box"',
        'class="download-link"',
        'class="upload-area"',
        'class="read-more"',
        'class="pad-top shadow-sm"',
        'class="navigate-step"',
        'class="canvas-preview"',
        'id="download-section"',
        'id="upload-form"',
        'id="read-next"',
        'id="navigate-home"',
    ],
)
def test_html_to_markdown_preserves_substring_lookalike_classes_and_ids(attr: str):
    html = f"""
    <h2>Important Section</h2>
    <div {attr}>
      <p>Keep this <a href="/hc/en-us/articles/100">relative link</a>.</p>
    </div>
    """
    md = html_to_markdown(html)
    assert "## Important Section" in md
    assert "Keep this [relative link](/hc/en-us/articles/100)." in md


@pytest.mark.parametrize(
    "attr",
    [
        'class="nav"',
        'class="top-nav"',
        'class="main_nav"',
        'class="nav-bar primary"',
        'class="dropdown-menu"',
        'class="sidebar-widget"',
        'class="hero-banner"',
        'class="promo-box"',
        'class="ad-slot"',
        'class="google-ads"',
        'class="AD-BANNER"',
        'id="Cookie-Consent"',
        'id="nav-drawer"',
    ],
)
def test_html_to_markdown_strips_actual_noise_classes_and_ids(attr: str):
    html = f"""
    <h2>Article Title</h2>
    <div {attr}><p>Noise text to remove</p></div>
    <p>Real body content.</p>
    """
    md = html_to_markdown(html)
    assert "Noise text to remove" not in md
    assert "## Article Title" in md
    assert "Real body content." in md


def test_html_to_markdown_strips_nested_noise_inside_preserved_container():
    html = """
    <div class="downloads-section">
      <aside>Related promo</aside>
      <p>Download the installer here.</p>
      <div class="ad-slot">Sponsored link</div>
    </div>
    """
    md = html_to_markdown(html)
    assert "Download the installer here." in md
    assert "Related promo" not in md
    assert "Sponsored link" not in md
