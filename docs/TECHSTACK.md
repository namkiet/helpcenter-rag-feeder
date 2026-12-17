# Tech Stack

| Layer | Technology / Library | Purpose |
| :--- | :--- | :--- |
| **Language** | Python 3.12 | Core runtime for scraping, conversion, sync, and CLI |
| **HTTP Client** | `requests` | Zendesk Help Center API pagination and fetching |
| **HTML Cleaning & Markdown** | `beautifulsoup4`, `markdownify` | Noise removal (`nav`, `script`, ads) and HTML-to-Markdown conversion |
| **AI & Vector Store** | `google-genai` (`>=1.0.0`, tested on 3.11) | Gemini File Search Store management, chunked upload, and RAG Q&A (`gemini-3.5-flash-lite`) |
| **Configuration** | `python-dotenv` | Environment variable loading (`.env`, `GEMINI_API_KEY`) |
| **Testing** | `pytest` | Unit tests for scraper, converter, chunk estimation, and delta sync |
| **Containerization** | Docker | `Dockerfile` for single-run execution (`runs once and exits 0`) |
| **Scheduler / Hosting** | GitHub Actions | `.github/workflows/daily-sync.yml` runs the Docker image daily at `02:00 UTC` (+ manual `workflow_dispatch`) |
