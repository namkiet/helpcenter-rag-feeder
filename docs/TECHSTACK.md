# Tech Stack

| Layer | Technology / Library | Purpose |
| :--- | :--- | :--- |
| **Language** | Python 3.12 | Core runtime for scraping, conversion, sync, and CLI |
| **HTTP Client** | `requests` | Zendesk Help Center API pagination and fetching |
| **HTML Cleaning & Markdown** | `beautifulsoup4`, `markdownify` | Noise removal (`nav`, `script`, ads) and HTML-to-Markdown conversion |
| **AI & Vector Store** | `google-genai` (v3.10.0) | Gemini File Search Store management, chunked upload, and RAG Q&A (`gemini-3.5-flash`) |
| **Configuration** | `python-dotenv` | Environment variable loading (`.env`, `GEMINI_API_KEY`) |
| **Testing** | `pytest` | Unit tests for scraper, converter, chunk estimation, and delta sync |
| **Containerization** | Docker | `Dockerfile` for single-run execution (`runs once and exits 0`) |
| **Scheduler / Hosting** | TBD | Daily cron/container hosting platform |
