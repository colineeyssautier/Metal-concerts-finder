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
        self.parser_funnel: Dict[str, int] = {}
        self.parser_rejection_samples: List[Dict[str, Any]] = []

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

    def set_parser_funnel(self, funnel: Dict[str, Any]) -> None:
        normalized: Dict[str, int] = {}
        for key, value in (funnel or {}).items():
            try:
                normalized[str(key)] = int(value or 0)
            except (TypeError, ValueError):
                normalized[str(key)] = 0
        self.parser_funnel = normalized

    def add_parser_rejection_samples(self, samples: List[Dict[str, Any]]) -> None:
        for sample in samples or []:
            entry = deepcopy(sample) if isinstance(sample, dict) else {"raw_value": sample}
            if len(self.parser_rejection_samples) >= self.sample_limit:
                self.parser_rejection_samples.pop(0)
            self.parser_rejection_samples.append(entry)

    def _top_examples_by_bucket(self, samples: List[Dict[str, Any]], limit: int = 3) -> Dict[str, List[str]]:
        grouped: Dict[str, List[str]] = {}
        for sample in samples:
            bucket = str(sample.get("_diagnostic_bucket") or sample.get("rule_name") or "other")
            label = str(
                sample.get("groupe")
                or sample.get("groupe_nom")
                or sample.get("name")
                or sample.get("raw_text_excerpt")
                or "unknown"
            )
            grouped.setdefault(bucket, [])
            if len(grouped[bucket]) < limit:
                grouped[bucket].append(label)
        return grouped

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
        parser_funnel_line = ""
        if self.parser_funnel:
            ordered_keys = [
                "fetched_ok",
                "jsonld_candidates",
                "html_candidates",
                "noise_rejected",
                "missing_required_fields",
                "missing_date",
                "no_event_signal_rejected",
                "strict_metal_rejected",
                "normalized_ok",
            ]
            chunks = []
            for key in ordered_keys:
                if key in self.parser_funnel:
                    chunks.append(f"{key}={self.parser_funnel.get(key, 0)}")
            if chunks:
                parser_funnel_line = "Parser Funnel: " + " | ".join(chunks)

        top_examples = self._top_examples_by_bucket(self.rejection_samples)
        parser_examples = self._top_examples_by_bucket(self.parser_rejection_samples)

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
                parser_funnel_line,
                (
                    "Top Examples (final): "
                    + ", ".join(
                        f"{bucket}: {values}" for bucket, values in list(top_examples.items())[:3]
                    )
                    if top_examples
                    else "Top Examples (final): none"
                ),
                (
                    "Top Examples (parser): "
                    + ", ".join(
                        f"{bucket}: {values}" for bucket, values in list(parser_examples.items())[:3]
                    )
                    if parser_examples
                    else "Top Examples (parser): none"
                ),
                f"Rejection Samples Stored: {len(self.rejection_samples)}",
                "------------------------",
            ]
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source_name": self.source_name,
            "counters": dict(self.counters),
            "parser_funnel": dict(self.parser_funnel),
            "efficiency_percent": self.efficiency_percent,
            "top_blocker": self.top_blocker,
            "rejection_samples": self._json_safe(self.rejection_samples),
            "parser_rejection_samples": self._json_safe(self.parser_rejection_samples),
            "top_examples": self._json_safe(self._top_examples_by_bucket(self.rejection_samples)),
            "parser_top_examples": self._json_safe(self._top_examples_by_bucket(self.parser_rejection_samples)),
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
