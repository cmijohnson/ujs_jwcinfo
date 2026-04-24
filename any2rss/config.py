"""Configuration loading and validation."""

from pathlib import Path
from typing import Any

import yaml

DEFAULT_CONFIG = {
    "server": {
        "host": "0.0.0.0",
        "port": 8000,
    },
    "feed": {
        "title": "any2rss",
        "description": "Auto-generated RSS feeds",
        "language": "zh-cn",
        "base_url": "http://localhost:8000",
    },
    "request": {
        "timeout": 15,
        "delay": 2,
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "proxy": None,
    },
    "sites": [],
}


def deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge override into base."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(path: str | Path) -> dict[str, Any]:
    """Load and validate configuration from YAML file."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path, encoding="utf-8") as f:
        user_config = yaml.safe_load(f) or {}

    config = deep_merge(DEFAULT_CONFIG, user_config)
    _validate(config)
    return config


def _validate(config: dict) -> None:
    """Basic validation of config structure."""
    if not config.get("sites"):
        raise ValueError("No sites configured. Add at least one site in config.yaml")

    for i, site in enumerate(config["sites"]):
        if not site.get("name"):
            raise ValueError(f"Site #{i}: 'name' is required")
        if not site.get("url"):
            raise ValueError(f"Site #{i} ({site['name']}): 'url' is required")
        if not site.get("selectors", {}).get("item"):
            raise ValueError(
                f"Site #{i} ({site['name']}): 'selectors.item' is required"
            )
