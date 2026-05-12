#!/usr/bin/env python3
"""
GitHub Actions entrypoint: scrapes concerts-metal.com and POSTs results to Fly.io.
Run from API_2/backend/ directory.

Required env vars:
  METAL_API_KEY  - matches METAL_API_KEY set on Fly.io
  API_URL        - default: https://metal-finder-api.fly.dev
  MAX_PAGES      - default: 60
"""
import os
import sys
import requests
from dotenv import load_dotenv

load_dotenv()

from parsers.parser_metal_concerts import scrape_concerts_metal


def main():
    api_url = os.environ.get("API_URL", "https://metal-finder-api.fly.dev").rstrip("/")
    api_key = os.environ.get("METAL_API_KEY", "")
    max_pages = int(os.environ.get("MAX_PAGES", "60"))

    if not api_key:
        print("ERROR: METAL_API_KEY environment variable not set")
        sys.exit(1)

    concerts = scrape_concerts_metal(max_pages=max_pages)

    if not concerts:
        print("No concerts found — Cloudflare may be blocking. Exiting cleanly.")
        sys.exit(0)

    batch_size = 50
    total_inserted = 0
    print(f"\nSending {len(concerts)} concerts to {api_url} in batches of {batch_size}...")

    for i in range(0, len(concerts), batch_size):
        batch = concerts[i:i + batch_size]
        print(f"  Batch {i // batch_size + 1}: sending {len(batch)} concerts...")
        try:
            resp = requests.post(
                f"{api_url}/api/internal/ingest-concerts",
                json=batch,
                headers={"x-api-key": api_key, "Content-Type": "application/json"},
                timeout=180,
            )
            resp.raise_for_status()
            result = resp.json()
            inserted = result.get("inserted", 0)
            total_inserted += inserted
            print(f"  → inserted={inserted}")
        except requests.HTTPError as e:
            print(f"  HTTP error: {e.response.status_code} — {e.response.text[:300]}")
        except Exception as e:
            print(f"  Error: {e}")

    print(f"\nDone. Total inserted: {total_inserted} / {len(concerts)}")


if __name__ == "__main__":
    main()
