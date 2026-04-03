import json
import os
from datetime import datetime
from typing import Any, Dict

SCRAPING_METRICS_FILE = os.path.join(os.path.dirname(__file__), ".scraping_metrics.json")


def load_scraping_metrics() -> Dict[str, Any]:
    if not os.path.exists(SCRAPING_METRICS_FILE):
        return {}

    try:
        with open(SCRAPING_METRICS_FILE, "r", encoding="utf-8") as file:
            return json.load(file)
    except Exception:
        return {}


def save_scraping_metrics(metrics: Dict[str, Any]) -> None:
    payload = {
        **metrics,
        "updated_at": datetime.now().isoformat(),
    }

    with open(SCRAPING_METRICS_FILE, "w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2, ensure_ascii=False)
