import json
from collections import Counter, defaultdict
from pathlib import Path

path = Path('metrics_data/events.jsonl')
if not path.exists():
    print('NO_METRICS_FILE')
    raise SystemExit(0)

inserted = Counter()
rejected = Counter()
rejected_code = Counter()
source_totals = defaultdict(lambda: {'inserted':0,'rejected':0})

with path.open('r', encoding='utf-8') as f:
    for line in f:
        line=line.strip()
        if not line:
            continue
        try:
            ev=json.loads(line)
        except Exception:
            continue
        source = str(ev.get('source') or 'unknown')
        event_type = str(ev.get('event_type') or '').lower()
        if event_type == 'concert_inserted':
            inserted[source]+=1
            source_totals[source]['inserted'] += 1
        elif event_type == 'concert_rejected':
            rejected[source]+=1
            source_totals[source]['rejected'] += 1
            rejected_code[str(ev.get('rejection_code') or 'unknown')] += 1

print('=== HISTORICAL_METRICS ===')
print(f"TOTAL_INSERTED={sum(inserted.values())}")
print(f"TOTAL_REJECTED={sum(rejected.values())}")
print('TOP_SOURCES_BY_INSERTED')
for src, n in inserted.most_common(15):
    rej = source_totals[src]['rejected']
    total = n + rej
    ratio = (n/total*100) if total else 0
    print(f"{src}|inserted={n}|rejected={rej}|success_pct={ratio:.1f}")
print('TOP_REJECTION_CODES')
for code, n in rejected_code.most_common(10):
    print(f"{code}|count={n}")
print('=== END ===')
