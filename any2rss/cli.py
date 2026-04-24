"""CLI entry point — run once or in a loop, optional HTTP server."""

import argparse
import logging
import sys
import time
from pathlib import Path

from .config import load_config
from .scraper import Scraper
from .feed import FeedBuilder, STATE_DIR

logger = logging.getLogger(__name__)


def run_once(config: dict) -> dict[str, str]:
    """Scrape all sites once, generate feeds. Returns {site_name: xml}."""
    from .feed import _site_key

    scraper = Scraper(config["request"])
    builder = FeedBuilder(config["feed"])
    results: dict[str, str] = {}
    all_items: dict[str, list] = {}

    for site in config["sites"]:
        name = site["name"]
        try:
            html = scraper.fetch(site["url"], site)
            items = scraper.parse(html, site["url"], site)
            all_items[name] = items
            xml = builder.build(name, items)
            if xml:
                STATE_DIR.mkdir(exist_ok=True)
                path = STATE_DIR / f"{_site_key(name)}.xml"
                path.write_text(xml, encoding="utf-8")
                results[name] = xml
                logger.info(f"[{name}] Feed updated -> {path}")
            else:
                logger.info(f"[{name}] No changes")
        except Exception:
            logger.exception(f"[{name}] Failed to scrape")

    # 合订版：聚合所有栏目
    try:
        combined = builder.build_combined(all_items)
        results["__combined__"] = combined
    except Exception:
        logger.exception("Failed to build combined feed")

    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="any2rss",
        description="Convert any website to RSS feed",
    )
    parser.add_argument(
        "-c", "--config",
        default="config.yaml",
        help="Path to config file (default: config.yaml)",
    )
    parser.add_argument(
        "-l", "--loop",
        type=int,
        default=0,
        metavar="SECONDS",
        help="Run in a loop, polling every N seconds (default: run once)",
    )
    parser.add_argument(
        "-s", "--serve",
        action="store_true",
        help="Start HTTP server to serve generated feeds",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable debug logging",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        config = load_config(args.config)
    except (FileNotFoundError, ValueError) as e:
        logger.error(str(e))
        sys.exit(1)

    if args.serve:
        from .server import start_server
        host = config["server"]["host"]
        port = config["server"]["port"]
        start_server(host, port, str(STATE_DIR))

    if args.loop > 0:
        logger.info(f"Polling every {args.loop} seconds. Ctrl+C to stop.")
        while True:
            run_once(config)
            time.sleep(args.loop)
    else:
        run_once(config)


if __name__ == "__main__":
    main()
