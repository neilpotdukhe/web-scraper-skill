# Pro Web Scraper Skill

A robust web scraping tool for AI agents with anti-bot evasion, retry logic, and structured output.

## Features

- **HTTP-first extraction** - Fast static content retrieval
- **Playwright fallback** - Headless browser for JS-rendered pages
- **Anti-bot evasion** - Stealth mode, realistic headers, delays
- **Smart retry logic** - Exponential backoff with jitter
- **Structured output** - Clean markdown extraction

## Installation

```bash
pip install -r requirements.txt
playwright install chromium
```

## Quick Start

```python
from web_scraper import scrape_url

result = scrape_url("https://example.com/article")
print(result["content"])  # Clean markdown
print(result["title"])
print(result["metadata"])
```

## Configuration

Set environment variables:
- `MAX_RETRIES` (default: 3)
- `REQUEST_TIMEOUT` (default: 30)
- `STEALTH_DELAY_MIN` (default: 1)
- `STEALTH_DELAY_MAX` (default: 3)

## License

MIT
