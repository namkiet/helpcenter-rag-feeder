# Architecture

## 1. System Overview
The system is designed as a **stateless CLI batch job** (runs once, syncs only the delta, logs counts, and exits `0`), rather than a continuously running HTTP server.

```mermaid
flowchart LR
    A["Zendesk API\nsupport.optisigns.com"] --> B["scraper.py\nFetch & Filter Drafts"]
    B --> C["markdown_converter.py\nClean HTML & Add Article URL"]
    C --> D["data/articles/*.md\nSHA-256 Hash"]
    D --> E["vector_store.py\nDelta Check via custom_metadata"]
    E -->|ADDED| F["Upload + Chunk 500/50\nGemini File Search Store"]
    E -->|UPDATED| G["Delete Old Doc + Re-upload"]
    E -->|SKIPPED| H["No-op"]
    F & G & H --> I["Logs & data/history.json"]
```

## 2. Module Responsibilities
- `main.py`: CLI entry point (`--limit`, `--scrape-only`, `--dry-run`, `--ask`), orchestrates the pipeline, and appends run summaries to `data/history.json`.
- `src/scraper.py`: Paginates the Zendesk Help Center API, filters out drafts and empty bodies, and builds `Article` records with collision-free `<id>-<slug>` identifiers.
- `src/markdown_converter.py`: Strips navigation/script/ad elements via BeautifulSoup, converts HTML to Markdown via `markdownify`, prepends citation metadata (`Article URL:`), and computes SHA-256 `content_hash`.
- `src/vector_store.py`: Manages Gemini File Search Store operations (`get_or_create_store`, `list_existing_documents`, `sync_articles_to_store`, `ask_assistant`), retry/exponential backoff, and chunk estimation.
- `Dockerfile`: `python:3.12-slim` image (`ENTRYPOINT ["python"]`, `CMD ["main.py"]`) so `docker run -e GEMINI_API_KEY=... <image> main.py` runs once and exits `0`.
- `.github/workflows/ci.yml`: CI workflow on push/PR that runs `ruff check` and `pytest -v -m "not e2e"`.
- `.github/workflows/daily-sync.yml`: Daily (`02:00 UTC`) GitHub Actions job that builds the image, runs the delta sync, and uploads `data/history.json` as an artifact (public run logs).
- `tests/`:
  - `tests/unit/`: Isolated unit tests per component (`test_scraper.py`, `test_markdown_converter.py`, `test_vector_store.py`) with mocked external APIs.
  - `tests/integration/`: Multi-module CLI pipeline tests (`test_cli_pipeline.py`) with mocked HTTP/Gemini services.
  - `tests/e2e/`: Live end-to-end tests (`test_live_e2e.py`, enabled via `RUN_E2E=1`).

## 3. Stateless Delta Sync Flow
1. On startup, `sync_articles_to_store` calls `documents.list` on the target Gemini File Search Store to build a lookup map `{article_id -> ExistingDoc(name, content_hash)}`.
2. Each scraped article is compared against the store:
   - Missing `article_id` → **ADDED** (upload new document).
   - Matching `article_id` with different `content_hash` → **UPDATED** (delete old document with `force=True`, then upload new version).
   - Matching `article_id` and identical `content_hash` → **SKIPPED**.
