# Helpcenter RAG Feeder

Automated pipeline that scrapes Zendesk Help Center articles, normalizes them into clean Markdown, and syncs deltas to a **Gemini File Search Store** via API.

## Setup

1. Create and activate a Python 3.12+ virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # Linux/macOS:
   source .venv/bin/activate
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Configure environment variables:
   ```bash
   cp .env.sample .env
   ```
   Set `GEMINI_API_KEY` in `.env`.

## How to Run Locally

- **Full scrape + delta sync to Gemini File Search Store:**
  ```bash
  python main.py
  ```
- **Test with a small batch or dry run:**
  ```bash
  python main.py --limit 35 --dry-run
  python main.py --limit 5
  ```
- **Query the assistant from CLI:**
  ```bash
  python main.py --ask "How do I add a YouTube video?"
  ```
- **Run with Docker:**
  ```bash
  docker build -t helpcenter-rag-feeder .
  docker run --rm -e GEMINI_API_KEY=your_gemini_api_key helpcenter-rag-feeder main.py
  ```
- **Run unit tests:**
  ```bash
  pytest -v -m "not e2e"
  ```

## Chunking Strategy

Each scraped article is saved as `<slug>.md` with a metadata header (`Title`, `Article URL`, `Article ID`, `Updated At`) so the assistant can cite `Article URL:` accurately. Uploads use Gemini File Search Store's `chunking_config` (`white_space_config`: `max_tokens_per_chunk=500`, `max_overlap_tokens=50`), balancing semantic context preservation with clean 1-to-1 document mapping for delta updates.

## Daily Job Logs

- **Cloud Job Logs:** [GitHub Actions — Daily Helpcenter RAG Sync](https://github.com/namkiet/helpcenter-rag-feeder/actions/workflows/daily-sync.yml) (runs daily at `02:00 UTC` via Docker and uploads `data/history.json` as an artifact).
- Local run history is recorded in `data/history.json`.

## Assistant Screenshot

Query: `python main.py --ask "How do I add a YouTube video?"`

![OptiBot Assistant answering "How do I add a YouTube video?" with cited Article URL](docs/assistant-screenshot.png)
