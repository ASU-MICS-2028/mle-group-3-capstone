"""Download the 15 Breathe Accra sites from OpenAQ's public archive (no key).

Safe to rerun: files already on disk are skipped. See docs/breathe_accra_check.md.
"""

from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.openaq import download, list_keys


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=config.OPENAQ_RAW_DIR, type=Path)
    parser.add_argument("--workers", default=4, type=int)
    args = parser.parse_args()
    session = requests.Session()
    # The archive sometimes times out a connection; retry with a growing pause.
    retry = Retry(total=6, backoff_factor=1, status_forcelist=(429, 500, 502, 503, 504))
    session.mount("https://", HTTPAdapter(max_retries=retry, pool_maxsize=args.workers))
    failed = []

    def fetch(key: str) -> bool:
        # A timeout mid-file is not covered by Retry above, so try each file a few times.
        for attempt in range(5):
            try:
                return download(key, args.out, session)
            except requests.RequestException:
                time.sleep(2**attempt)
        failed.append(key)
        return False

    for location_id in config.BREATHE_ACCRA_LOCATION_IDS:
        keys = list_keys(location_id, session)
        with ThreadPoolExecutor(args.workers) as pool:
            fetched = sum(pool.map(fetch, keys))
        print(f"{location_id}: {len(keys)} files listed, {fetched} downloaded", flush=True)
    print(f"failed after 5 tries: {len(failed)}" + "".join(f"\n  {k}" for k in failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
