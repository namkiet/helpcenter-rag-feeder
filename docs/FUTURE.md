# Future Improvements & Extra Credit

Planned enhancements after completing the core pipeline and Docker/cloud deployment:

1. **Local Version Snapshots & Trash Bin (Phase 2 Lifecycle History):**
   - Before overwriting an updated `<slug>.md` or when an article is removed upstream, archive the previous version into `data/articles/.trash/<timestamp>_<slug>.md` (or `.versions/`) for easy diffing and rollback.
2. **Upstream Deletion Sync:**
   - Detect `article_id` entries present in the Gemini File Search Store that no longer exist in the latest Zendesk API response, remove them from the store, and log a `deleted` count.
3. **Docker & CI/CD Automation:**
   - Add a minimal `python:3.12-slim` `Dockerfile` (`docker run -e API_KEY=... main.py` exits `0`).
   - Add a GitHub Actions workflow to run `pytest` automatically on every push.
4. **Rate-Limited Concurrency & Retrieval Evaluation:**
   - Introduce a bounded worker pool with token-bucket rate limiting to speed up initial full-corpus indexing (~399 articles) without triggering `429` errors.
   - Experiment with heading-aware Markdown pre-chunking and benchmark retrieval quality against a curated Q&A evaluation set.
