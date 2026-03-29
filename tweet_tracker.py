# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BLOCK 2: tweet_tracker.py — Musk Tweet Tracker
#
# Scrapes xtracker.io — the official resolution source
# for Polymarket. It shows the post counter,
# average posting speed, and projected pace.
#
# Every call saves a snapshot to a JSON file,
# which is later used to build history for analysis.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

import re
import json
import os
from typing import Optional
import requests
from datetime import datetime, timedelta
from pathlib import Path

HISTORY_FILE = Path(__file__).parent / "tweet_history.json"


# ── 2.1 Scraping xtracker.io ────────────────────────────────────────
# The site returns HTML with all active trackers.
# Regex extracts Post Counter, Avg Post Per Day, Pace
# and the date range for each tracker.

def fetch_xtracker_data() -> dict:
    resp = requests.get("https://www.xtracker.io", timeout=15)
    resp.raise_for_status()
    html = resp.text

    counters = re.findall(r"Post Counter:\s*(\d+)", html)
    avg_per_day = re.findall(r"Avg Post Per Day\s*[:\n\s]*(\d+\.?\d*)", html)
    paces = re.findall(r"Pace\s*[:\n\s]*(\d+)\s*Posts", html)
    date_ranges = re.findall(
        r"(\w+ \d+,?\s*\d*:?\d*\s*[AP]?M?\s*\w*)\s*-\s*"
        r"(\w+ \d+,?\s*\d*:?\d*\s*[AP]?M?\s*\w*)",
        html,
    )

    trackers = []
    for i, counter in enumerate(counters):
        tracker = {
            "post_count": int(counter),
            "avg_per_day": float(avg_per_day[i]) if i < len(avg_per_day) else None,
            "pace": int(paces[i]) if i < len(paces) else None,
            "date_range": {
                "start": date_ranges[i][0] if i < len(date_ranges) else None,
                "end": date_ranges[i][1] if i < len(date_ranges) else None,
            },
        }
        trackers.append(tracker)

    return {
        "fetched_at": datetime.utcnow().isoformat(),
        "trackers": trackers,
    }


# ── 2.2 Local snapshot history ───────────────────────────────────────
# Every request to xtracker is saved to tweet_history.json.
# Keeps 90 days of data. Used later to compute daily averages.

def load_history() -> list:
    if HISTORY_FILE.exists():
        with open(HISTORY_FILE) as f:
            return json.load(f)
    return []


def save_snapshot(snapshot: dict):
    history = load_history()
    history.append(snapshot)

    cutoff = (datetime.utcnow() - timedelta(days=90)).isoformat()
    history = [h for h in history if h.get("fetched_at", "") > cutoff]

    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)


# ── 2.3 Reconstruct daily data ──────────────────────────────────────
# Groups snapshots by day and extracts avg_per_day.
# This feeds directly into the wave analyzer.

def get_daily_counts(history: list) -> list:
    if not history:
        return []

    daily = {}
    for snap in sorted(history, key=lambda x: x["fetched_at"]):
        date = snap["fetched_at"][:10]
        for tracker in snap.get("trackers", []):
            avg = tracker.get("avg_per_day")
            if avg:
                daily[date] = {
                    "date": date,
                    "avg_per_day": avg,
                    "post_count": tracker["post_count"],
                    "pace": tracker.get("pace"),
                }

    return list(daily.values())


# ── 2.4 Current posting rate ────────────────────────────────────────
# Takes the tracker with the shortest active period —
# it reflects the current pace most accurately.

def estimate_current_daily_rate(data: dict) -> Optional[float]:
    trackers = data.get("trackers", [])
    if not trackers:
        return None

    best = min(trackers, key=lambda t: t.get("post_count", float("inf")))
    return best.get("avg_per_day")


# ── 2.5 Main entry point ────────────────────────────────────────────
# One call: fetch data, save snapshot, return summary.

def get_current_status() -> dict:
    data = fetch_xtracker_data()
    save_snapshot(data)
    daily_rate = estimate_current_daily_rate(data)

    return {
        "timestamp": data["fetched_at"],
        "daily_rate": daily_rate,
        "trackers": data["trackers"],
        "history_size": len(load_history()),
    }


# ── 2.6 Run: python tweet_tracker.py ────────────────────────────────

if __name__ == "__main__":
    print("Fetching xtracker.io data...")
    try:
        status = get_current_status()
        print(f"\nTimestamp: {status['timestamp']}")
        print(f"Current daily rate: {status['daily_rate']:.1f} tweets/day")
        print(f"History snapshots: {status['history_size']}")

        for i, t in enumerate(status["trackers"]):
            print(f"\nTracker #{i+1}:")
            print(f"  Posts: {t['post_count']}")
            print(f"  Avg/day: {t['avg_per_day']}")
            print(f"  Pace: {t['pace']}")
            print(f"  Range: {t['date_range']['start']} -> {t['date_range']['end']}")
    except Exception as e:
        print(f"Error: {e}")
        print("Using demo data for illustration...")
        print(f"\nDemo daily rate: 34.3 tweets/day")
