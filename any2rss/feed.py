"""RSS feed generation and state management."""

import json
import hashlib
import logging
import re
from pathlib import Path
from datetime import datetime, timezone

from feedgen.feed import FeedGenerator

from .scraper import FeedItem

logger = logging.getLogger(__name__)
STATE_DIR = Path(__file__).parent.parent / "state"


def _parse_date(raw: str) -> datetime | None:
    """Best-effort date parsing for common formats."""
    raw = raw.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M"):
        try:
            return datetime.strptime(raw, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    # MM-DD → assume current year
    m = re.match(r"^(\d{1,2})-(\d{1,2})$", raw)
    if m:
        return datetime(2026, int(m.group(1)), int(m.group(2)), tzinfo=timezone.utc)
    return None


def _site_key(name: str) -> str:
    """Generate a filesystem-safe key from site name."""
    slug = re.sub(r"[^\w一-鿿-]", "_", name)
    slug = re.sub(r"_+", "_", slug).strip("_")
    return slug or hashlib.md5(name.encode()).hexdigest()[:12]


class FeedBuilder:
    """Generates RSS XML from feed items, tracks state to detect changes."""

    def __init__(self, feed_cfg: dict):
        self.feed_cfg = feed_cfg
        STATE_DIR.mkdir(exist_ok=True)

    def build(self, site_name: str, items: list[FeedItem]) -> str | None:
        """Build RSS XML string. Returns None if no new items since last run."""
        new_items = self._filter_new(site_name, items)
        if not new_items:
            logger.info(f"[{site_name}] No new items, skipping feed update")
            return None

        logger.info(f"[{site_name}] {len(new_items)} new items, generating feed")
        fg = FeedGenerator()
        base_url = self.feed_cfg.get("base_url", "http://localhost:8000")
        feed_id = f"{base_url}/{_site_key(site_name)}.xml"

        fg.id(feed_id)
        fg.title(f"{self.feed_cfg.get('title', 'any2rss')} - {site_name}")
        fg.link(href=feed_id, rel="self")
        fg.description(
            self.feed_cfg.get("description", f"RSS feed for {site_name}")
        )
        fg.language(self.feed_cfg.get("language", "zh-cn"))
        fg.lastBuildDate(datetime.now(timezone.utc))

        # Feed contains ALL current items (not just new ones)
        for item in items:
            fe = fg.add_entry()
            entry_id = item.link or hashlib.sha256(
                item.title.encode()
            ).hexdigest()
            fe.id(entry_id)
            fe.title(item.title or "Untitled")
            if item.link:
                fe.link(href=item.link)
            if item.content:
                fe.description(item.content)
            if item.date:
                parsed = _parse_date(item.date)
                if parsed:
                    fe.published(parsed)

        self._save_state(site_name, items)
        return fg.rss_str(pretty=True).decode("utf-8")

    def get_cached(self, site_name: str) -> str | None:
        """Return last generated XML if available."""
        path = STATE_DIR / f"{_site_key(site_name)}.xml"
        if path.exists():
            return path.read_text(encoding="utf-8")
        return None

    def build_combined(self, all_items: dict[str, list[FeedItem]]) -> str:
        """Build a single combined feed from all sites.

        Args:
            all_items: {site_name: [FeedItem, ...]}
        """
        fg = FeedGenerator()
        base_url = self.feed_cfg.get("base_url", "http://localhost:8000")
        feed_id = f"{base_url}/all.xml"

        fg.id(feed_id)
        fg.title(f"{self.feed_cfg.get('title', 'any2rss')} - 全部合订")
        fg.link(href=feed_id, rel="self")
        fg.description("所有栏目聚合订阅")
        fg.language(self.feed_cfg.get("language", "zh-cn"))
        fg.lastBuildDate(datetime.now(timezone.utc))

        # Tagged items with source info
        tagged: list[tuple[datetime | None, str, FeedItem]] = []
        for site_name, items in all_items.items():
            for item in items:
                parsed = _parse_date(item.date) if item.date else None
                tagged.append((parsed, site_name, item))

        # Sort by date descending, undated items last
        tagged.sort(key=lambda t: t[0] or datetime.min, reverse=True)

        seen_ids: set[str] = set()
        for parsed, site_name, item in tagged:
            entry_id = item.link or hashlib.sha256(
                item.title.encode()
            ).hexdigest()
            if entry_id in seen_ids:
                continue
            seen_ids.add(entry_id)

            fe = fg.add_entry()
            fe.id(entry_id)
            fe.title(f"[{site_name}] {item.title or 'Untitled'}")
            if item.link:
                fe.link(href=item.link)
            if item.content:
                fe.description(item.content)
            fe.category(term=site_name)
            if parsed:
                fe.published(parsed)

        xml = fg.rss_str(pretty=True).decode("utf-8")
        path = STATE_DIR / "all.xml"
        path.write_text(xml, encoding="utf-8")
        logger.info(f"Combined feed -> {path}")
        return xml

    def _filter_new(
        self, site_name: str, items: list[FeedItem]
    ) -> list[FeedItem]:
        """Return only items not seen before."""
        seen = self._load_seen(site_name)
        new_items = []
        for item in items:
            key = item.link or item.title
            if key and key not in seen:
                new_items.append(item)
        return new_items

    def _load_seen(self, site_name: str) -> set[str]:
        path = STATE_DIR / f"{_site_key(site_name)}_seen.json"
        if path.exists():
            try:
                return set(json.loads(path.read_text(encoding="utf-8")))
            except (json.JSONDecodeError, TypeError):
                return set()
        return set()

    def _save_state(self, site_name: str, items: list[FeedItem]) -> None:
        key = _site_key(site_name)
        seen = {item.link or item.title for item in items if item.link or item.title}
        (STATE_DIR / f"{key}_seen.json").write_text(
            json.dumps(list(seen), ensure_ascii=False), encoding="utf-8"
        )
