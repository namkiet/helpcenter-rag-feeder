# Test Suite Matrix

## Legend

- 🟢 **Real** — Executes against real local filesystem (`tmp_path`) or live external APIs
- 🟡 **Mock** — Stubbed/mocked via `unittest.mock` (`requests.Session.get`, `genai.Client`, `time.sleep`)
- ⚪ **Not used** — Not exercised by this test group

## Coverage Matrix

| Case | Test File | Component | Filesystem | Zendesk API | Gemini File Search Store | Gemini LLM (`--ask`) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| Build URL/title slugs safely | `unit/test_scraper.py` | `scraper` | ⚪ | ⚪ | ⚪ | ⚪ |
| Paginate, filter drafts, respect limit & HTTP errors | `unit/test_scraper.py` | `scraper` | ⚪ | 🟡 | ⚪ | ⚪ |
| Clean HTML to Markdown, preserve links/code, hash | `unit/test_markdown_converter.py` | `markdown_converter` | 🟢 | ⚪ | ⚪ | ⚪ |
| Estimate chunk count & retry 429/disconnect backoff | `unit/test_vector_store.py` | `vector_store` | ⚪ | ⚪ | 🟡 | ⚪ |
| Reuse store, delta sync (`add`/`update`/`skip`/`fail`), `--ask` | `unit/test_vector_store.py` | `vector_store` | 🟢 | ⚪ | 🟡 | 🟡 |
| CLI `--dry-run` writes `.md` files & `history.json` | `integration/test_cli_pipeline.py` | `Full (dry-run)` | 🟢 | 🟡 | ⚪ | ⚪ |
| CLI exits `1` when `GEMINI_API_KEY` is missing | `integration/test_cli_pipeline.py` | `cli` | ⚪ | ⚪ | ⚪ | ⚪ |
| CLI full sync + `--ask` end-to-end with mocked APIs | `integration/test_cli_pipeline.py` | `Full` | 🟢 | 🟡 | 🟡 | 🟡 |
| Live Zendesk Help Center scrape (`--limit 2`) | `e2e/test_live_e2e.py` | `scraper` | ⚪ | 🟢 | ⚪ | ⚪ |
| Live full pipeline: scrape, upload store, `--ask` | `e2e/test_live_e2e.py` | `Full` | 🟢 | 🟢 | 🟢 | 🟢 |

## Running Tests

```bash
# Run all offline unit + integration tests (17 tests)
pytest -v -m "not e2e"

# Run live E2E tests against Zendesk + Gemini APIs (requires GEMINI_API_KEY)
RUN_E2E=1 pytest -v -m e2e
```
