# Design & Coding Decisions

This document captures the technical and architectural decisions agreed upon before and during implementation.

## 1. Scrape Scope (`support.optisigns.com`)
- **Decision:** Scrape all published articles via the Zendesk Help Center API (`/api/v2/help_center/en-us/articles.json?per_page=100`), with an optional `--limit N` flag for quick testing.
- **Rationale:** Ensures coverage well above the `≥ 30` articles requirement and guarantees key support articles (such as `"How do I add a YouTube video?"`) are included.

## 2. Markdown Format & Citation Metadata
- **Decision:** Save each article as `<article_id>-<slug>.md` with a structured metadata header (`# Title`, `Article URL:`, `Article ID:`, `Updated At:`), preserving relative links, headings, and fenced code blocks while stripping `<nav>`, `<script>`, `<style>`, and ad/menu elements.
- **Rationale:** The assistant system prompt requires citing `Article URL:` lines; embedding the URL at the top of each Markdown file ensures retrieval chunks always carry the exact source URL. Prefixing with `article_id` prevents filename collisions.

## 3. Vector Store & Chunking Strategy
- **Decision:** Use **Gemini File Search Store** (`google-genai` SDK) with built-in `chunking_config` (`max_tokens_per_chunk=500`, `max_overlap_tokens=50`), mapping 1 article to 1 document in the store.
- **Rationale:** Keeps delta management (`added` / `updated` / `skipped`) simple and avoids multiplying API upload calls (reducing rate-limit risk on Gemini Free Tier compared to pre-chunking into thousands of files).

## 4. Delta Detection & Lifecycle Tracking
- **Decision (Phase 1):** Store `custom_metadata` (`article_id`, `content_hash`, `updated_at`, `html_url`) directly on each Gemini File Search Store document as the stateless Source of Truth, combined with structured console logging and a local `data/history.json` audit trail.
- **Rationale:** Remains 100% stateless across ephemeral Docker runs in the cloud while still recording run-level lifecycle history locally. (Can be extended later with `.trash/` / `.versions/` snapshots.)

## 5. Upload Concurrency, Rate Limits & Error Handling
- **Decision:** Upload files sequentially with **Retry + Exponential Backoff (with jitter)** on transient errors (`429`, `5xx`, timeouts). If a single article still fails after retries, log the error (`failed += 1`) and continue processing the remaining articles.
- **Rationale:** Respects Gemini Free Tier rate limits and prevents a single transient failure from aborting an entire scheduled job.

## 6. CLI Architecture & Testing
- **Decision:** Build `main.py` as a single-run CLI batch job (`runs once and exits 0`) supporting `--limit`, `--scrape-only`, `--dry-run`, and `--ask`, alongside a `pytest` unit test suite.
- **Rationale:** Matches the daily cron/Docker execution model (`runs once and exits 0`) and covers the bonus unit testing criteria.

## 7. Daily Scheduler: GitHub Actions
- **Decision:** Run the Docker image once per day (`cron: 0 2 * * *`) via GitHub Actions, with `GEMINI_API_KEY` in repo Secrets.
- **Rationale:** Free, no extra infrastructure, and run logs are public at the repo's Actions tab (required deliverable). Trade-offs: cron may start late under load, and GitHub pauses scheduled workflows after 60 days without repo activity.

## 8. Q&A Model
- **Decision:** Default `--ask` model is `gemini-3.5-flash-lite` (override via `GEMINI_MODEL`).
- **Rationale:** `gemini-3.5-flash` took ~1.5–2+ minutes per File Search query; `flash-lite` answers in ~4.5s with correct citations. `gemini-2.5-flash` is unavailable to new users.
