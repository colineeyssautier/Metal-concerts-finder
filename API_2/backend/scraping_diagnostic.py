from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime
from typing import Any, Dict, List


class ScrapingDiagnostic:
    COUNTER_KEYS = (
        "raw_found",
        "rejected_date",
        "rejected_geo",
        "rejected_genre",
        "duplicates",
        "inserted",
    )

    BLOCKER_LABELS = {
        "rejected_date": "Date",
        "rejected_geo": "Geo",
        "rejected_genre": "Genre",
        "duplicates": "Duplicates",
    }

    def __init__(self, source_name: str = "Unknown Source", raw_found: int = 0, sample_limit: int = 10):
        self.source_name = source_name
        self.sample_limit = sample_limit
        self.counters: Dict[str, int] = {key: 0 for key in self.COUNTER_KEYS}
        self.counters["raw_found"] = max(int(raw_found or 0), 0)
        self.rejection_samples: List[Dict[str, Any]] = []

    def increment(self, key: str, amount: int = 1) -> None:
        if key not in self.counters:
            raise KeyError(f"Unknown diagnostic counter: {key}")
        self.counters[key] += amount

    def record_inserted(self) -> None:
        self.increment("inserted")

    def record_rejected_date(self, item: Dict[str, Any], reason: str) -> None:
        self._record_rejection("rejected_date", "DATE", item, reason)

    def record_rejected_geo(self, item: Dict[str, Any], reason: str) -> None:
        self._record_rejection("rejected_geo", "GEO", item, reason)

    def record_rejected_genre(self, item: Dict[str, Any], reason: str) -> None:
        self._record_rejection("rejected_genre", "GENRE", item, reason)

    def record_duplicate(self, item: Dict[str, Any], reason: str) -> None:
        self._record_rejection("duplicates", "DUPLICATE", item, reason)

    def _record_rejection(self, counter_key: str, label: str, item: Dict[str, Any], reason: str) -> None:
        self.increment(counter_key)
        self._store_sample(counter_key, item, reason)
        print(f"[REJECT][{label}] - Artist: '{self._extract_artist(item)}' - Reason: {reason}")

    def _store_sample(self, counter_key: str, item: Dict[str, Any], reason: str) -> None:
        sample = deepcopy(item) if isinstance(item, dict) else {"raw_value": item}
        sample["_diagnostic_bucket"] = counter_key
        sample["_diagnostic_reason"] = reason
        if len(self.rejection_samples) >= self.sample_limit:
            self.rejection_samples.pop(0)
        self.rejection_samples.append(sample)

    def _extract_artist(self, item: Dict[str, Any]) -> str:
        if not isinstance(item, dict):
            return "Unknown"
        return str(
            item.get("groupe")
            or item.get("groupe_nom")
            or item.get("name")
            or item.get("raw_title")
            or "Unknown"
        )

    @property
    def efficiency_percent(self) -> float:
        raw_found = self.counters.get("raw_found", 0)
        inserted = self.counters.get("inserted", 0)
        if raw_found <= 0:
            return 0.0
        return round((inserted / raw_found) * 100, 2)

    @property
    def top_blocker(self) -> str:
        blockers = {
            key: self.counters.get(key, 0)
            for key in ("rejected_date", "rejected_geo", "rejected_genre", "duplicates")
        }
        top_key, top_value = max(blockers.items(), key=lambda item: item[1], default=("none", 0))
        if top_value <= 0:
            return "None"
        return f"{self.BLOCKER_LABELS.get(top_key, top_key)} ({top_value})"

    def render_audit(self) -> str:
        return "\n".join(
            [
                "--- AUDIT DE SESSION ---",
                f"Source: {self.source_name}",
                f"Raw Found: {self.counters['raw_found']}",
                f"Inserted: {self.counters['inserted']}",
                f"Efficacite: {self.efficiency_percent}%",
                f"Top Bloqueur: {self.top_blocker}",
                (
                    "Rejets: "
                    f"date={self.counters['rejected_date']} | "
                    f"geo={self.counters['rejected_geo']} | "
                    f"genre={self.counters['rejected_genre']} | "
                    f"duplicates={self.counters['duplicates']}"
                ),
                f"Rejection Samples Stored: {len(self.rejection_samples)}",
                "------------------------",
            ]
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_name": self.source_name,
            "counters": dict(self.counters),
            "efficiency_percent": self.efficiency_percent,
            "top_blocker": self.top_blocker,
            "rejection_samples": self._json_safe(self.rejection_samples),
        }

    def _json_safe(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {str(key): self._json_safe(raw_value) for key, raw_value in value.items()}
        if isinstance(value, list):
            return [self._json_safe(item) for item in value]
        if isinstance(value, tuple):
            return [self._json_safe(item) for item in value]
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        return value
