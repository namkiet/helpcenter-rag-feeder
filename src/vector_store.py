"""Gemini File Search Store client with delta sync, retry/backoff, and Q&A helper."""

import logging
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional, TypeVar

from google import genai
from google.genai import types

from src.scraper import Article

logger = logging.getLogger(__name__)

T = TypeVar("T")

MAX_TOKENS_PER_CHUNK = 500
MAX_OVERLAP_TOKENS = 50

SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""


@dataclass(frozen=True)
class ExistingDoc:
    """Metadata of a document currently stored in Gemini File Search Store."""

    name: str
    article_id: str
    content_hash: str
    updated_at: str
    display_name: str


@dataclass
class SyncStats:
    """Summary counts and lifecycle events for a sync run."""

    added: int = 0
    updated: int = 0
    skipped: int = 0
    failed: int = 0
    files_embedded: int = 0
    chunks_embedded: int = 0
    events: list[dict] = field(default_factory=list)


def estimate_chunks(
    text: str,
    max_tokens: int = MAX_TOKENS_PER_CHUNK,
    overlap: int = MAX_OVERLAP_TOKENS,
) -> int:
    """Estimate number of chunks produced for a Markdown document."""
    if not text.strip():
        return 0
    # Approximate token count (~1.33 tokens per whitespace-delimited word)
    approx_tokens = max(1, (len(text.split()) * 4) // 3)
    if approx_tokens <= max_tokens:
        return 1
    stride = max(1, max_tokens - overlap)
    return 1 + ((approx_tokens - max_tokens + stride - 1) // stride)


def _is_retryable_error(exc: Exception) -> bool:
    msg = str(exc).upper()
    retry_markers = (
        "429",
        "500",
        "502",
        "503",
        "504",
        "RESOURCE_EXHAUSTED",
        "UNAVAILABLE",
        "TIMEOUT",
        "DISCONNECTED",
        "RESET",
    )
    if any(marker in msg for marker in retry_markers):
        return True
    return isinstance(exc, (TimeoutError, ConnectionError))


def with_retry(
    fn: Callable[[], T],
    max_retries: int = 5,
    base_delay: float = 2.0,
    action_name: str = "API call",
) -> T:
    """Execute `fn` with exponential backoff and jitter on transient errors."""
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except Exception as exc:
            if attempt >= max_retries or not _is_retryable_error(exc):
                raise
            delay = base_delay * (2**attempt) + random.uniform(0, 1.0)
            logger.warning(
                "%s failed (%s). Retrying in %.1fs (attempt %d/%d)...",
                action_name,
                exc,
                delay,
                attempt + 1,
                max_retries,
            )
            time.sleep(delay)
    raise RuntimeError(f"Unreachable retry exit for {action_name}")


def get_or_create_store(
    client: genai.Client,
    store_name: Optional[str] = None,
    display_name: str = "optibot-knowledge-base",
) -> str:
    """Return an existing File Search Store resource name or create a new one."""
    if store_name:
        logger.info("Using configured File Search Store: %s", store_name)
        return store_name

    for store in with_retry(lambda: list(client.file_search_stores.list()), action_name="list stores"):
        if getattr(store, "display_name", None) == display_name and getattr(store, "name", None):
            logger.info("Reusing existing File Search Store '%s': %s", display_name, store.name)
            return store.name

    created = with_retry(
        lambda: client.file_search_stores.create(
            config=types.CreateFileSearchStoreConfig(display_name=display_name)
        ),
        action_name="create store",
    )
    logger.info("Created new File Search Store '%s': %s", display_name, created.name)
    return created.name


def _extract_metadata_map(doc) -> dict[str, str]:
    meta: dict[str, str] = {}
    for item in getattr(doc, "custom_metadata", None) or []:
        key = getattr(item, "key", None)
        if not key:
            continue
        if getattr(item, "string_value", None) is not None:
            meta[key] = item.string_value
        elif getattr(item, "numeric_value", None) is not None:
            meta[key] = str(item.numeric_value)
    return meta


def list_existing_documents(client: genai.Client, store_name: str) -> dict[str, ExistingDoc]:
    """List documents in a File Search Store keyed by `article_id`."""
    docs_by_id: dict[str, ExistingDoc] = {}
    pager = with_retry(
        lambda: list(client.file_search_stores.documents.list(parent=store_name)),
        action_name="list documents",
    )
    for doc in pager:
        meta = _extract_metadata_map(doc)
        article_id = meta.get("article_id")
        if not article_id:
            continue
        docs_by_id[article_id] = ExistingDoc(
            name=doc.name,
            article_id=article_id,
            content_hash=meta.get("content_hash", ""),
            updated_at=meta.get("updated_at", ""),
            display_name=getattr(doc, "display_name", "") or "",
        )
    logger.info("Found %d indexed articles in store %s.", len(docs_by_id), store_name)
    return docs_by_id


def _upload_and_wait(
    client: genai.Client,
    store_name: str,
    article: Article,
    md_path: Path,
    content_hash: str,
) -> None:
    config = types.UploadToFileSearchStoreConfig(
        mime_type="text/markdown",
        display_name=f"{article.slug}.md",
        custom_metadata=[
            types.CustomMetadata(key="article_id", string_value=str(article.id)),
            types.CustomMetadata(key="content_hash", string_value=content_hash),
            types.CustomMetadata(key="updated_at", string_value=article.updated_at),
            types.CustomMetadata(key="html_url", string_value=article.html_url),
        ],
        chunking_config=types.ChunkingConfig(
            white_space_config=types.WhiteSpaceConfig(
                max_tokens_per_chunk=MAX_TOKENS_PER_CHUNK,
                max_overlap_tokens=MAX_OVERLAP_TOKENS,
            )
        ),
    )

    op = with_retry(
        lambda: client.file_search_stores.upload_to_file_search_store(
            file_search_store_name=store_name,
            file=str(md_path),
            config=config,
        ),
        action_name=f"upload {article.slug}.md",
    )

    while not op.done:
        time.sleep(1.5)
        op = with_retry(lambda: client.operations.get(op), action_name=f"poll {article.slug}.md")

    if getattr(op, "error", None):
        raise RuntimeError(f"Upload operation failed for {article.slug}.md: {op.error}")


def sync_articles_to_store(
    client: Optional[genai.Client],
    store_name: Optional[str],
    items: list[tuple[Article, Path, str]],
    dry_run: bool = False,
) -> SyncStats:
    """Sync scraped Markdown articles to Gemini File Search Store using delta detection."""
    stats = SyncStats()
    existing: dict[str, ExistingDoc] = {}
    if not dry_run:
        assert client is not None and store_name is not None
        existing = list_existing_documents(client, store_name)

    for article, md_path, content_hash in items:
        key = str(article.id)
        md_text = md_path.read_text(encoding="utf-8")
        est_chunks = estimate_chunks(md_text)
        prev = existing.get(key)

        if prev is None:
            action = "ADDED"
        elif prev.content_hash != content_hash:
            action = "UPDATED"
        else:
            stats.skipped += 1
            continue

        if dry_run:
            if action == "ADDED":
                stats.added += 1
            else:
                stats.updated += 1
            stats.files_embedded += 1
            stats.chunks_embedded += est_chunks
            stats.events.append(
                {
                    "action": action,
                    "article_id": article.id,
                    "slug": article.slug,
                    "updated_at": article.updated_at,
                    "chunks": est_chunks,
                }
            )
            logger.info("[DRY-RUN] %s %s.md (est. %d chunks)", action, article.slug, est_chunks)
            continue

        try:
            if action == "UPDATED" and prev is not None:
                with_retry(
                    lambda: client.file_search_stores.documents.delete(
                        name=prev.name,
                        config={"force": True},
                    ),
                    action_name=f"delete old {article.slug}.md",
                )

            _upload_and_wait(client, store_name, article, md_path, content_hash)

            if action == "ADDED":
                stats.added += 1
            else:
                stats.updated += 1
            stats.files_embedded += 1
            stats.chunks_embedded += est_chunks
            stats.events.append(
                {
                    "action": action,
                    "article_id": article.id,
                    "slug": article.slug,
                    "updated_at": article.updated_at,
                    "chunks": est_chunks,
                }
            )
            logger.info("%s %s.md (%d est. chunks)", action, article.slug, est_chunks)
        except Exception as exc:
            stats.failed += 1
            logger.error("Failed to sync %s.md (id=%s): %s", article.slug, article.id, exc)

    return stats


def ask_assistant(
    client: genai.Client,
    store_name: str,
    question: str,
    model: str = "gemini-3.5-flash-lite",
) -> str:
    """Query the Gemini assistant grounded on the File Search Store."""
    response = with_retry(
        lambda: client.models.generate_content(
            model=model,
            contents=question,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                tools=[types.Tool(file_search=types.FileSearch(file_search_store_names=[store_name]))],
            ),
        ),
        action_name="ask assistant",
    )
    return response.text or ""
