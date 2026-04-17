#!/usr/bin/env python
"""Test simple du scraper_service avec Razibus"""

import asyncio
from scraper_service import scraper_service

print('🧪 Test du scraping Razibus via scraper_service\n')

service = scraper_service
active = service.get_active_sources()
print(f'Sources actives: {len(active)}\n')

# Chercher Razibus
for source in active:
    if 'razibus' in source['id'].lower():
        print(f'Trouvé source: {source["name"]}')
        try:
            concerts = service._scrape_source(source)
            print(f'✅ {len(concerts)} concerts scrappés desde Razibus')
            if concerts:
                first = concerts[0]
                print(f'\nExemple de concert:')
                print(f'  Groupe: {first.get("name", "Unknown")[:60]}')
                print(f'  Date: {first.get("date", "Unknown")}')
                print(f'  Ville: {first.get("city", "Unknown")}')
                print(f'  Source: {first.get("source_id", "Unknown")}')
        except Exception as e:
            print(f'❌ Erreur scraping: {type(e).__name__}: {e}')
        break

print('\n✅ Test terminé')
