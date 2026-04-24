"""Web scraping and content extraction."""

import time
import logging
from dataclasses import dataclass, field
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)


@dataclass
class FeedItem:
    """A single extracted feed entry."""
    title: str = ""
    link: str = ""
    content: str = ""
    date: str = ""
    extra: dict = field(default_factory=dict)


class Scraper:
    """Fetches and parses a website into feed items."""

    def __init__(self, global_request_cfg: dict):
        self.timeout = global_request_cfg.get("timeout", 15)
        self.delay = global_request_cfg.get("delay", 2)
        self.user_agent = global_request_cfg.get("user_agent", "")
        self.proxy = global_request_cfg.get("proxy")
        self._last_request_time: float = 0

    def _get_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update({"User-Agent": self.user_agent})
        if self.proxy:
            session.proxies = {"http": self.proxy, "https": self.proxy}
        return session

    def _throttle(self) -> None:
        elapsed = time.time() - self._last_request_time
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self._last_request_time = time.time()

    def fetch(self, url: str, site_cfg: dict) -> str:
        """Fetch page HTML with throttling and optional site-level overrides."""
        self._throttle()
        headers = {}
        if site_cfg.get("headers"):
            headers.update(site_cfg["headers"])

        session = self._get_session()
        logger.info(f"Fetching: {url}")
        resp = session.get(
            url,
            timeout=site_cfg.get("timeout", self.timeout),
            headers=headers,
        )
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding or "utf-8"
        return resp.text

    def parse(self, html: str, base_url: str, site_cfg: dict) -> list[FeedItem]:
        """Parse HTML into a list of FeedItems using CSS selectors."""
        soup = BeautifulSoup(html, "lxml")
        selectors = site_cfg["selectors"]
        items = soup.select(selectors["item"])
        logger.info(f"Found {len(items)} items with selector '{selectors['item']}'")

        results: list[FeedItem] = []
        for tag in items:
            item = FeedItem(
                title=self._extract(tag, selectors.get("title"), base_url),
                link=self._extract(tag, selectors.get("link"), base_url, is_url=True),
                content=self._extract(tag, selectors.get("content"), base_url),
                date=self._extract(tag, selectors.get("date"), base_url),
            )
            if item.title or item.link:
                results.append(item)
        return results

    @staticmethod
    def _extract(
        tag: Tag,
        selector: str | None,
        base_url: str,
        is_url: bool = False,
    ) -> str:
        """Extract text or attribute from a tag using a selector/expression.

        Supported formats:
          - "h2 a"           → text of first match
          - "a @href"        → href attribute of first match
          - "img @src"       → src attribute of first match
          - ".content @html" → inner HTML of first match
          - None             → empty string
        """
        if not selector:
            return ""

        # Check for attribute extraction: "selector @attr"
        attr = None
        parts = selector.rsplit("@", 1)
        if len(parts) == 2:
            selector, attr = parts[0].strip(), parts[1].strip()

        if not selector:
            return ""

        matched = tag.select_one(selector)
        if not matched:
            return ""

        if attr == "html":
            # Return inner HTML (children without the wrapper tag)
            val = "".join(str(c) for c in matched.children)
        elif attr:
            val = matched.get(attr, "")
        else:
            val = matched.get_text(strip=True)

        val = str(val).strip()
        if is_url and val and not val.startswith(("http://", "https://", "javascript:")):
            val = urljoin(base_url, val)
        return val
