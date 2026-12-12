#!/usr/bin/env python3
"""
Record a baseline of Google Custom Search results before the search backend
is migrated (see docs/development/GOOGLE_CSE_MIGRATION_PLAN.md).

Manual real-API script: it is NOT run by pytest or CI. It calls the Google
Custom Search JSON API with the keys in config.yaml and uses roughly
40 queries (inside the 100/day free tier). Run it before the API closes on
01/01/2027, then run the same citation set against the replacement backend
and compare.

What it records, per configured engine (Jade.io, comprehensive, AustLII):
  1. For each citation in CITATIONS: whether search_legal_database_via_cse
     verifies it, the URL, and any error (an error is recorded, not treated
     as "not found").
  2. For each query in GENERIC_QUERIES: the top 5 result links.

Output: outputs/claude_search_baseline_<YYYYMMDD_HHMMSS>.json

The real citations below are well-known High Court decisions plus one Act;
the fabricated ones must NOT verify. Check the list before relying on it.
The generic queries contain no matter details and should stay that way.

Usage:
    python test-scripts/search_baseline.py
"""

import json
import os
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from litassist.config import get_config  # noqa: E402
from litassist.citation.google_cse import search_legal_database_via_cse  # noqa: E402

# (citation, expected_to_exist)
CITATIONS = [
    ("[1992] HCA 23", True),  # Mabo v Queensland (No 2)
    ("(1992) 175 CLR 1", True),
    ("[1992] HCA 58", True),  # Rogers v Whitaker
    ("(1936) 55 CLR 499", True),  # House v The King
    ("[1938] HCA 34", True),  # Briginshaw v Briginshaw
    ("(1959) 101 CLR 298", True),  # Jones v Dunkel
    ("[1988] HCA 7", True),  # Waltons Stores (Interstate) Ltd v Maher
    ("Evidence Act 1995 (Cth)", True),
    ("[2099] FCA 999", False),
    ("(2097) 999 CLR 1", False),
    ("Imaginary Aliens Act 2099 (Cth)", False),
]

GENERIC_QUERIES = [
    "adverse inference failure to call witness",
    "standard of proof civil serious allegations",
    "appellate review of discretionary judgment",
]

DELAY_SECONDS = float(os.environ.get("CSE_RATE_LIMIT_DELAY", "1.5"))


def _engines(config):
    engines = [("Jade.io", config.cse_id)]
    if getattr(config, "cse_id_comprehensive", None):
        engines.append(("Comprehensive legal sources", config.cse_id_comprehensive))
    if getattr(config, "cse_id_austlii", None):
        engines.append(("AustLII", config.cse_id_austlii))
    return engines


def _citation_results(engines):
    results = []
    for citation, expected in CITATIONS:
        for name, cse_id in engines:
            entry = {
                "citation": citation,
                "expected_to_exist": expected,
                "engine": name,
            }
            try:
                found, url, snippet = search_legal_database_via_cse(
                    citation, cse_id=cse_id, cse_name=name
                )
                entry.update({"found": found, "url": url, "snippet": snippet})
            except Exception as e:
                entry.update({"found": None, "error": f"{type(e).__name__}: {e}"})
            results.append(entry)
            print(f"{name:28} {citation:35} {entry.get('found')}")
            time.sleep(DELAY_SECONDS)
    return results


def _query_results(engines, config):
    from googleapiclient.discovery import build

    service = build(
        "customsearch", "v1", developerKey=config.g_key, cache_discovery=False
    )
    results = []
    for query in GENERIC_QUERIES:
        for name, cse_id in engines:
            entry = {"query": query, "engine": name}
            try:
                res = service.cse().list(q=query, cx=cse_id, num=5).execute()
                entry["links"] = [item.get("link", "") for item in res.get("items", [])]
            except Exception as e:
                entry["error"] = f"{type(e).__name__}: {e}"
            results.append(entry)
            print(f"{name:28} {query:45} {len(entry.get('links', []))} links")
            time.sleep(DELAY_SECONDS)
    return results


def main():
    config = get_config()
    engines = _engines(config)
    started = datetime.now()

    baseline = {
        "backend": "google_custom_search_json_api",
        "started": started.isoformat(timespec="seconds"),
        "engines": [name for name, _ in engines],
        "citations": _citation_results(engines),
        "queries": _query_results(engines, config),
    }

    out_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "outputs"
    )
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(
        out_dir, f"claude_search_baseline_{started.strftime('%Y%m%d_%H%M%S')}.json"
    )
    with open(out_path, "w") as f:
        json.dump(baseline, f, indent=2)

    errors = sum(1 for r in baseline["citations"] + baseline["queries"] if "error" in r)
    wrong = sum(
        1
        for r in baseline["citations"]
        if r.get("found") is not None and r["found"] != r["expected_to_exist"]
    )
    print(f"\nWrote {out_path}")
    print(f"Errors: {errors}. Citation results differing from expectation: {wrong}.")
    print(
        "A real citation may legitimately be missed by one engine and found by another."
    )


if __name__ == "__main__":
    main()
