"""CLI entry point for OptiBot Mini-Clone scraper and Gemini File Search delta sync."""

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from google import genai

from src.markdown_converter import save_markdown
from src.scraper import fetch_articles
from src.vector_store import ask_assistant, get_or_create_store, sync_articles_to_store

logger = logging.getLogger("optibot-sync")


def resolve_api_key() -> Optional[str]:
    """Read Gemini API key from GEMINI_API_KEY."""
    return os.getenv("GEMINI_API_KEY")


def append_history(history_path: Path, entry: dict) -> None:
    """Append a run summary entry to local history.json."""
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history: list[dict] = []
    if history_path.exists():
        try:
            history = json.loads(history_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            history = []
    history.append(entry)
    history_path.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="OptiSigns Help Center Scraper & Gemini Vector Store Sync")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of articles to scrape (for testing)")
    parser.add_argument("--scrape-only", action="store_true", help="Only scrape and convert to Markdown; skip upload")
    parser.add_argument("--dry-run", action="store_true", help="Simulate upload and log counts without calling Gemini")
    parser.add_argument("--ask", type=str, default=None, help="Ask a question to the Gemini File Search assistant")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/articles"),
        help="Directory to write <slug>.md files (default: data/articles)",
    )
    parser.add_argument(
        "--history-file",
        type=Path,
        default=Path("data/history.json"),
        help="Path to local run history JSON (default: data/history.json)",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    load_dotenv()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    args = build_parser().parse_args(argv)
    store_display_name = os.getenv("GEMINI_STORE_DISPLAY_NAME", "optibot-knowledge-base")
    configured_store_name = os.getenv("GEMINI_FILE_SEARCH_STORE_NAME") or None
    model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    if args.ask:
        api_key = resolve_api_key()
        if not api_key:
            logger.error("Missing GEMINI_API_KEY environment variable.")
            return 1
        client = genai.Client(api_key=api_key)
        store_name = get_or_create_store(client, configured_store_name, store_display_name)
        answer = ask_assistant(client, store_name, args.ask, model=model_name)
        print(answer)
        return 0

    articles = fetch_articles(limit=args.limit)
    saved_items = []
    for article in articles:
        md_path, content_hash = save_markdown(article, args.output_dir)
        saved_items.append((article, md_path, content_hash))

    logger.info("Saved %d Markdown files to %s.", len(saved_items), args.output_dir)

    if args.scrape_only:
        return 0

    if args.dry_run:
        stats = sync_articles_to_store(None, None, saved_items, dry_run=True)
    else:
        api_key = resolve_api_key()
        if not api_key:
            logger.error("Missing GEMINI_API_KEY environment variable.")
            return 1
        client = genai.Client(api_key=api_key)
        store_name = get_or_create_store(client, configured_store_name, store_display_name)
        stats = sync_articles_to_store(client, store_name, saved_items, dry_run=False)

    logger.info(
        "Sync complete | added=%d updated=%d skipped=%d failed=%d | files_embedded=%d chunks_embedded=%d",
        stats.added,
        stats.updated,
        stats.skipped,
        stats.failed,
        stats.files_embedded,
        stats.chunks_embedded,
    )

    append_history(
        args.history_file,
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_scraped": len(saved_items),
            "added": stats.added,
            "updated": stats.updated,
            "skipped": stats.skipped,
            "failed": stats.failed,
            "files_embedded": stats.files_embedded,
            "chunks_embedded": stats.chunks_embedded,
            "events": stats.events,
        },
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
