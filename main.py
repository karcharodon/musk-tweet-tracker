#!/usr/bin/env python3
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BLOCK 6: main.py — Main Dashboard
#
# Ties all modules into a single CLI panel.
# One run = full picture: current pace, wave phase,
# forecast, best structures, NO opportunities.
#
# python main.py              — full dashboard
# python main.py --monitor    — continuous monitoring (every 30 min)
# python main.py --stats      — trade stats only
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

import sys
import time
import argparse
from datetime import datetime

from polymarket_client import search_tweet_markets, get_event_markets, print_markets_table
from tweet_tracker import get_current_status, load_history, get_daily_counts
from analyzer import (
    rolling_average,
    detect_wave_phase,
    forecast_range,
    score_ranges,
    find_no_corridor_plays,
)
from position_builder import (
    build_yes_structures,
    build_no_structures,
    build_corridor_no,
    format_position_report,
)
from trade_logger import print_stats
from config import MAX_STRUCTURE_COST


def run_dashboard():

    # ── 6.1 Header ──────────────────────────────────────────────────
    print("\n" + "=" * 70)
    print("  MUSK TWEET TRACKER — POLYMARKET DASHBOARD")
    print(f"  {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    print("=" * 70)

    # ── 6.2 Step 1: Current pace from xtracker.io ───────────────────
    # First, find out the current tweet count
    # and how fast Musk is posting.
    print("\n[1/4] Fetching tweet activity from xtracker.io...")
    try:
        status = get_current_status()
        daily_rate = status["daily_rate"] or 34.0
        print(f"  Current pace: {daily_rate:.1f} tweets/day")
        for t in status["trackers"]:
            rng = t["date_range"]
            print(f"  Counter: {t['post_count']} posts  |  "
                  f"{rng.get('start', '?')} -> {rng.get('end', '?')}")
    except Exception as e:
        print(f"  xtracker.io unavailable ({e}), using default rate")
        daily_rate = 34.0
        status = {"trackers": []}

    # ── 6.3 Step 2: Wave analysis ───────────────────────────────────
    # Determine phase: wave / calm / normal.
    # This is the key factor — if Musk is in a wave,
    # the forecast shifts significantly upward.
    print("\n[2/4] Analyzing tweet patterns...")
    history = load_history()
    daily_counts = get_daily_counts(history)
    daily_values = [d["avg_per_day"] for d in daily_counts] if daily_counts else [daily_rate]

    wave = detect_wave_phase(daily_values)
    avg = rolling_average(daily_values)

    print(f"  Phase: {wave['phase'].upper()}")
    print(f"  Trend: {wave['trend']:+.1f} tweets/day")
    print(f"  Rolling avg ({len(daily_values)}d): {avg:.1f}")
    print(f"  Confidence: {wave['confidence']:.0%}")

    # ── 6.4 Step 3: Fetch Polymarket markets ────────────────────────
    # Pull active tweet markets and display a price table.
    print("\n[3/4] Fetching Polymarket tweet markets...")
    try:
        events = search_tweet_markets()
        if not events:
            print("  No active tweet markets found.")
            return
    except Exception as e:
        print(f"  Polymarket API error: {e}")
        return

    for event in events[:3]:
        print_markets_table(event)
        markets = get_event_markets(event)

        if not markets:
            continue

        title = event.get("title", "").lower()
        total_days = 2 if "2" in title and "day" in title else 7

        days_elapsed = 0
        for tracker in status.get("trackers", []):
            if tracker.get("post_count"):
                if daily_rate > 0:
                    days_elapsed = tracker["post_count"] / daily_rate
                break

        current_count = status["trackers"][0]["post_count"] if status["trackers"] else 0

        # ── 6.5 Step 3b: Forecast ──────────────────────────────────
        # Blended forecast: mix of current pace and historical average.
        fc = forecast_range(
            current_count=current_count,
            days_elapsed=min(days_elapsed, total_days - 0.1),
            total_days=total_days,
            daily_avg=avg if avg > 0 else daily_rate,
        )

        print(f"\n  FORECAST (next {fc['days_remaining']:.1f} days):")
        print(f"  Projected total: {fc['projected_total']} tweets")
        print(f"  Range: {fc['low_estimate']} - {fc['high_estimate']}")
        print(f"  Pace: {fc['current_pace']}/day  |  Blended: {fc['blended_rate']}/day")

        # ── 6.6 Step 4: Build positions ─────────────────────────────
        # Find the best YES structures, NO outside forecast,
        # and corridor NO plays.
        print(f"\n[4/4] Building positions...")

        yes_structs = build_yes_structures(markets)
        no_structs = build_no_structures(
            markets,
            forecast_low=fc["low_estimate"],
            forecast_high=fc["high_estimate"],
        )
        corridor = build_corridor_no(
            markets,
            current_count=current_count,
            daily_rate=daily_rate,
            days_remaining=fc["days_remaining"],
        )

        report = format_position_report(yes_structs, no_structs, corridor)
        print(report)

        # ── 6.7 Score individual ranges ─────────────────────────────
        # For each range: landing probability,
        # edge vs market price, best side (YES/NO).
        try:
            scored = score_ranges(markets, fc)
            print(f"\n  RANGE SCORING (by edge)")
            print(f"  {'Range':<15} {'P(land)':<10} {'Side':<6} {'Edge':<10} {'Price'}")
            print(f"  {'-'*55}")
            for s in scored[:8]:
                rng = (f"{s['range_low']}-{s['range_high']}"
                       if s['range_high'] < 9999 else f"{s['range_low']}+")
                price = s['yes_price'] if s['best_side'] == 'YES' else s['no_price']
                print(f"  {rng:<15} {s['est_probability']*100:.1f}%{'':<5} "
                      f"{s['best_side']:<6} {s['best_edge']*100:+.1f}c{'':<5} "
                      f"{price*100:.1f}c")
        except ImportError:
            print("\n  (install scipy for range scoring: pip install scipy)")

    # ── 6.8 Trade stats ─────────────────────────────────────────────
    print_stats()


# ── 6.9 Monitor mode ────────────────────────────────────────────────
# Runs the dashboard in a loop. Default interval: every 30 minutes.
# Ctrl+C to stop.

def monitor_loop(interval_minutes: int = 30):
    print(f"Starting monitor mode (every {interval_minutes} min). Ctrl+C to stop.\n")
    while True:
        try:
            run_dashboard()
            print(f"\nNext update in {interval_minutes} minutes...")
            time.sleep(interval_minutes * 60)
        except KeyboardInterrupt:
            print("\nMonitor stopped.")
            break


# ── 6.10 Entry point ────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Musk Tweet Tracker Dashboard")
    parser.add_argument("--monitor", action="store_true",
                        help="Continuous monitoring mode")
    parser.add_argument("--interval", type=int, default=30,
                        help="Monitor interval in minutes")
    parser.add_argument("--stats", action="store_true",
                        help="Show trade stats only")
    args = parser.parse_args()

    if args.stats:
        print_stats()
    elif args.monitor:
        monitor_loop(args.interval)
    else:
        run_dashboard()
