"""
Pro Web Scraper Skill for AI Agents

Features:
- HTTP-first extraction (fast)
- Playwright fallback (JS rendering)
- Anti-bot evasion (stealth, delays, headers)
- Smart retry logic (exponential backoff)
- Structured markdown output
"""

import os
import time
import random
import logging
from typing import Optional, Dict, Any
from dataclasses import dataclass
from urllib.parse import urlparse

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Try to import optional dependencies
try:
    import requests
    from bs4 import BeautifulSoup
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False
    logger.warning("requests/bs4 not available, HTTP extraction disabled")

try:
    from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    logger.warning("playwright not available, browser fallback disabled")

try:
    import markdownify
    MARKDOWNIFY_AVAILABLE = True
except ImportError:
    MARKDOWNIFY_AVAILABLE = False


@dataclass
class ScrapeResult:
    """Structured result from web scraping"""
    url: str
    title: str
    content: str
    metadata: Dict[str, Any]
    success: bool
    error: Optional[str] = None
    method_used: str = "unknown"  # 'http', 'playwright', or 'failed'


class WebScraper:
    """Professional web scraper with anti-bot protection"""
    
    # Realistic browser headers
    DEFAULT_HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate, br',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'none',
        'Sec-Fetch-User': '?1',
        'Cache-Control': 'max-age=0',
    }
    
    def __init__(self):
        self.max_retries = int(os.getenv('MAX_RETRIES', 3))
        self.timeout = int(os.getenv('REQUEST_TIMEOUT', 30))
        self.delay_min = float(os.getenv('STEALTH_DELAY_MIN', 1))
        self.delay_max = float(os.getenv('STEALTH_DELAY_MAX', 3))
    
    def _random_delay(self):
        """Add random delay to appear human-like"""
        delay = random.uniform(self.delay_min, self.delay_max)
        time.sleep(delay)
    
    def _exponential_backoff(self, attempt: int):
        """Calculate backoff time with jitter"""
        base_delay = min(2 ** attempt, 60)  # Cap at 60 seconds
        jitter = random.uniform(0, 1)
        return base_delay + jitter
    
    def _extract_with_http(self, url: str) -> Optional[ScrapeResult]:
        """Try to extract content using HTTP requests (fast path)"""
        if not REQUESTS_AVAILABLE:
            return None
        
        try:
            self._random_delay()
            
            response = requests.get(
                url,
                headers=self.DEFAULT_HEADERS,
                timeout=self.timeout,
                allow_redirects=True
            )
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract title
            title = soup.find('title')
            title_text = title.get_text(strip=True) if title else ""
            
            # Extract main content (try common article containers)
            content_selectors = [
                'article', 'main', '[role="main"]',
                '.article-content', '.post-content', '.entry-content',
                '#content', '.content', '[itemprop="articleBody"]'
            ]
            
            content_html = None
            for selector in content_selectors:
                element = soup.select_one(selector)
                if element:
                    content_html = str(element)
                    break
            
            # Fallback to body if no article container found
            if not content_html:
                body = soup.find('body')
                if body:
                    # Remove scripts and styles
                    for script in body(["script", "style", "nav", "header", "footer"]):
                        script.decompose()
                    content_html = str(body)
            
            # Convert to markdown
            if MARKDOWNIFY_AVAILABLE and content_html:
                content_md = markdownify.markdownify(content_html, heading_style="ATX")
            else:
                # Plain text fallback
                content_md = soup.get_text(separator='\n', strip=True)
            
            return ScrapeResult(
                url=url,
                title=title_text,
                content=content_md,
                metadata={
                    'status_code': response.status_code,
                    'content_type': response.headers.get('content-type', 'unknown'),
                    'content_length': len(response.content)
                },
                success=True,
                method_used='http'
            )
            
        except Exception as e:
            logger.warning(f"HTTP extraction failed for {url}: {e}")
            return None
    
    def _extract_with_playwright(self, url: str) -> Optional[ScrapeResult]:
        """Fallback to Playwright for JS-rendered content"""
        if not PLAYWRIGHT_AVAILABLE:
            return None
        
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    headless=True,
                    args=[
                        '--disable-blink-features=AutomationControlled',
                        '--disable-web-security',
                        '--disable-features=IsolateOrigins,site-per-process',
                    ]
                )
                
                context = browser.new_context(
                    user_agent=self.DEFAULT_HEADERS['User-Agent'],
                    viewport={'width': 1920, 'height': 1080},
                    extra_http_headers={k: v for k, v in self.DEFAULT_HEADERS.items() if k != 'User-Agent'}
                )
                
                page = context.new_page()
                
                # Add stealth script to mask automation
                page.add_init_script("""
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    });
                    Object.defineProperty(navigator, 'plugins', {
                        get: () => [1, 2, 3, 4, 5]
                    });
                """)
                
                self._random_delay()
                
                page.goto(url, wait_until='networkidle', timeout=self.timeout * 1000)
                
                # Wait for content to load
                page.wait_for_load_state('domcontentloaded')
                
                # Extract title
                title = page.title()
                
                # Try to extract main content
                content_selectors = [
                    'article', 'main', '[role="main"]',
                    '.article-content', '.post-content', '.entry-content',
                    '#content', '.content'
                ]
                
                content_html = None
                for selector in content_selectors:
                    try:
                        element = page.query_selector(selector)
                        if element:
                            content_html = element.inner_html()
                            break
                    except:
                        continue
                
                # Fallback to body
                if not content_html:
                    body = page.query_selector('body')
                    if body:
                        content_html = body.inner_html()
                
                # Convert to markdown
                if content_html:
                    if MARKDOWNIFY_AVAILABLE:
                        content_md = markdownify.markdownify(content_html, heading_style="ATX")
                    else:
                        # Strip HTML tags manually
                        import re
                        content_md = re.sub('<[^<]+?>', '', content_html)
                else:
                    content_md = page.content()
                
                browser.close()
                
                return ScrapeResult(
                    url=url,
                    title=title,
                    content=content_md,
                    metadata={
                        'rendered': True,
                        'viewport': '1920x1080'
                    },
                    success=True,
                    method_used='playwright'
                )
                
        except PlaywrightTimeout:
            logger.warning(f"Playwright timeout for {url}")
            return None
        except Exception as e:
            logger.warning(f"Playwright extraction failed for {url}: {e}")
            return None
    
    def scrape(self, url: str) -> ScrapeResult:
        """
        Scrape a URL with automatic fallback and retry logic
        
        Strategy:
        1. Try HTTP extraction first (fast)
        2. If that fails, try Playwright (handles JS)
        3. Retry with exponential backoff
        """
        logger.info(f"Scraping: {url}")
        
        for attempt in range(self.max_retries):
            logger.info(f"Attempt {attempt + 1}/{self.max_retries}")
            
            # Try HTTP first
            result = self._extract_with_http(url)
            if result and result.success:
                logger.info(f"Success with HTTP method")
                return result
            
            # Fallback to Playwright
            result = self._extract_with_playwright(url)
            if result and result.success:
                logger.info(f"Success with Playwright method")
                return result
            
            # Wait before retry (except last attempt)
            if attempt < self.max_retries - 1:
                backoff = self._exponential_backoff(attempt)
                logger.info(f"Retrying in {backoff:.1f}s...")
                time.sleep(backoff)
        
        # All attempts failed
        return ScrapeResult(
            url=url,
            title="",
            content="",
            metadata={},
            success=False,
            error=f"Failed after {self.max_retries} attempts",
            method_used='failed'
        )


def scrape_url(url: str) -> Dict[str, Any]:
    """
    Simple interface for scraping a URL
    
    Returns dict with:
    - url: Original URL
    - title: Page title
    - content: Extracted content (markdown)
    - metadata: Additional info
    - success: Boolean
    - error: Error message (if failed)
    - method_used: 'http', 'playwright', or 'failed'
    """
    scraper = WebScraper()
    result = scraper.scrape(url)
    return {
        'url': result.url,
        'title': result.title,
        'content': result.content,
        'metadata': result.metadata,
        'success': result.success,
        'error': result.error,
        'method_used': result.method_used
    }


if __name__ == "__main__":
    # Test with example URLs
    test_urls = [
        "https://example.com",
        "https://news.ycombinator.com",
    ]
    
    for url in test_urls:
        print(f"\n{'='*60}")
        print(f"Testing: {url}")
        print('='*60)
        
        result = scrape_url(url)
        
        print(f"Success: {result['success']}")
        print(f"Method: {result['method_used']}")
        print(f"Title: {result['title'][:80]}...")
        print(f"Content length: {len(result['content'])} chars")
        
        if result['error']:
            print(f"Error: {result['error']}")
