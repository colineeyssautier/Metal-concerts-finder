from scraper_service import scraper_service
import ai_agent
from datetime import datetime

TARGET_SOURCES = [
    "supersonic-paris",
    "stereolux-nantes",
    "ninkasi-gerland-kao-lyon",
    "aeronef-lille",
    "rock-school-barbey-bordeaux",
    "garmonbozia-agenda",
    "metal-concerts-fr",
]

original_insert = ai_agent.inserer_directement_en_base

def fake_insert(*args, **kwargs):
    return True

ai_agent.inserer_directement_en_base = fake_insert

print("=== DRY RUN QUALITY BENCHMARK ===")
for sid in TARGET_SOURCES:
    src = next((s for s in scraper_service.sources if str(s.get("id")) == sid), None)
    if not src:
        print(f"{sid}: NOT_FOUND")
        continue

    try:
        raw = scraper_service._scrape_source(src)
        norm = scraper_service._normalize_concerts(raw, src)

        with_valid_date = 0
        with_future_date = 0
        metal_pass = 0
        for item in norm:
            dt = ai_agent.parse_concert_datetime(item.get("date"))
            if dt:
                with_valid_date += 1
                if dt >= datetime.now():
                    with_future_date += 1
            _, ok, _ = ai_agent._resolve_metal_genres(item)
            if ok:
                metal_pass += 1

        metrics = ai_agent.insert_future_concerts(
            norm,
            metrics_extra={"mode": "dry_run", "source_id": sid, "source_name": src.get("name")},
            persist_metrics=False,
            raise_on_error=False,
        )

        print(
            f"{sid}|raw={len(raw)}|normalized={len(norm)}|valid_date={with_valid_date}|future_date={with_future_date}|metal_pass={metal_pass}|dry_insertable={metrics.get('inserted',0)}|rejected={metrics.get('skipped',0)}"
        )
    except Exception as exc:
        print(f"{sid}|ERROR|{exc}")

ai_agent.inserer_directement_en_base = original_insert
print("=== END ===")
