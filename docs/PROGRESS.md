# Project Progress

Current implementation status against the assignment requirements.

## Completed
- [x] **Warm-up:** Created an OptiSigns trial account, tested OptiBot behavior, and configured a Gemini API key in `.env`.
- [x] **Scrape & Markdown Normalization (`src/scraper.py`, `src/markdown_converter.py`):**
  - Paginates Zendesk Help Center API (399 published articles available).
  - Converts HTML to clean Markdown preserving relative links, headings, and fenced code blocks, with `Article URL:` headers.
- [x] **Gemini File Search Store & Delta Sync (`src/vector_store.py`, `main.py`):**
  - Programmatic API upload via `google-genai` with `500/50` chunking config and file/chunk count logging.
  - Verified E2E with `--limit 5`:
    - Run 1: `added=5, updated=0, skipped=0 | files_embedded=5, chunks_embedded=26`.
    - Run 2: `added=0, updated=0, skipped=5` (verified stateless delta skipping).
    - Verified `--ask "How do I use Trash to restore deleted content?"` returning 5 concise bullets and `Article URL:`.
  - Full sync verified with `--ask "How do I add a YouTube video?"` on `gemini-3.5-flash-lite` (~4.5s, cites the YouTube article URL). Default model switched from `gemini-3.5-flash` (~1.5–2+ min per query) to `gemini-3.5-flash-lite`; `gemini-2.5-flash` is no longer available to new users.
- [x] **Test Suite (`tests/unit/`, `tests/integration/`, `tests/e2e/`):** Component unit tests (mocked external services), CLI integration tests, and opt-in live E2E tests (`RUN_E2E=1`) via `pytest`.
- [x] **Documentation:** `README.md`, `DECISION.md`, `PROGRESS.md`, `TECHSTACK.md`, `ARCHITECTURE.md`, `FUTURE.md`.
- [x] **Full Sync (`≥ 30` articles):** Indexed all 399 published articles into Gemini File Search Store (`added=97, updated=0, skipped=302, failed=0` on completion run).
- [x] **Dockerize:** Added `Dockerfile` (`ENTRYPOINT ["python"]`, `CMD ["main.py"]`) and `.dockerignore`.
- [x] **Daily Cloud Deployment:** Added `.github/workflows/daily-sync.yml` (`0 2 * * *` UTC cron + `workflow_dispatch`) and linked workflow logs in `README.md`.

## Remaining
- [ ] **Assistant Screenshot:** Run `--ask "How do I add a YouTube video?"` and attach the screenshot to `README.md`.
- [ ] **GitHub Secrets & First Cloud Run:** Add `GEMINI_API_KEY` to repo Secrets, push, and trigger `Daily Helpcenter RAG Sync` once to verify public cloud logs.
