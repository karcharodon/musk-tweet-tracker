# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BLOCK 5: trade_logger.py — Trade Journal
#
# Without a journal you're flying blind. A CSV file that logs
# every trade: date, structure, entry price, result.
#
# Over time this helps you understand which setups give
# the best win rate and which ones are better skipped.
#
# Rule: increase position size as your confidence grows.
# Start small. The stats will show you when to scale up.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

import csv
import os
from datetime import datetime
from pathlib import Path
from config import TRADES_CSV

TRADES_PATH = Path(__file__).parent / TRADES_CSV


# ── 5.1 Record structure ────────────────────────────────────────────
# Each trade captures not just P&L, but also context:
# wave phase, daily rate, how many days had elapsed.
# This provides data for ML and manual analysis.

FIELDS = [
    "id",
    "timestamp",
    "market_type",              # "2d" or "7d"
    "side",                     # "YES" or "NO"
    "strategy",                 # "structure", "corridor_no", "directional_no"
    "ranges",                   # e.g. "200-224, 225-249"
    "entry_cost",               # total cost of the structure
    "exit_price",               # price received on exit (or 1.0/0.0)
    "result",                   # "win", "loss", "breakeven", "open"
    "pnl",                      # profit/loss in dollars
    "tweet_count",              # actual final tweet count
    "notes",                    # free text
    "daily_rate_at_entry",
    "phase_at_entry",           # "wave", "calm", "normal"
    "days_elapsed_at_entry",
]


def _ensure_csv():
    if not TRADES_PATH.exists():
        with open(TRADES_PATH, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()


# ── 5.2 Log a new trade ─────────────────────────────────────────────

def log_trade(trade: dict):
    _ensure_csv()

    trade.setdefault("id", datetime.utcnow().strftime("%Y%m%d%H%M%S"))
    trade.setdefault("timestamp", datetime.utcnow().isoformat())
    trade.setdefault("result", "open")
    trade.setdefault("pnl", 0)
    trade.setdefault("notes", "")

    with open(TRADES_PATH, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writerow({k: trade.get(k, "") for k in FIELDS})

    print(f"  Trade logged: {trade['side']} {trade['ranges']} @ {trade['entry_cost']}")


# ── 5.3 Update a trade (close with result) ──────────────────────────

def update_trade(trade_id: str, updates: dict):
    _ensure_csv()
    rows = []
    with open(TRADES_PATH, "r", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row["id"] == trade_id:
                row.update(updates)
            rows.append(row)

    with open(TRADES_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


# ── 5.4 Read all trades ─────────────────────────────────────────────

def get_all_trades() -> list:
    _ensure_csv()
    with open(TRADES_PATH, "r", newline="") as f:
        return list(csv.DictReader(f))


# ── 5.5 Analytics: win rate, ROI, breakdown by strategy ─────────────
# Key metrics: total P&L, win rate, ROI,
# plus breakdowns by strategy (structure / corridor_no)
# and market type (2d / 7d).

def get_stats() -> dict:
    trades = get_all_trades()
    closed = [t for t in trades if t["result"] in ("win", "loss", "breakeven")]

    if not closed:
        return {
            "total_trades": len(trades),
            "open_trades": len(trades),
            "closed_trades": 0,
            "message": "No closed trades yet",
        }

    wins = [t for t in closed if t["result"] == "win"]
    losses = [t for t in closed if t["result"] == "loss"]

    total_pnl = sum(float(t.get("pnl", 0) or 0) for t in closed)
    total_invested = sum(float(t.get("entry_cost", 0) or 0) for t in closed)

    stats_by_strategy = {}
    for t in closed:
        strat = t.get("strategy", "unknown")
        if strat not in stats_by_strategy:
            stats_by_strategy[strat] = {"wins": 0, "losses": 0, "pnl": 0}
        if t["result"] == "win":
            stats_by_strategy[strat]["wins"] += 1
        elif t["result"] == "loss":
            stats_by_strategy[strat]["losses"] += 1
        stats_by_strategy[strat]["pnl"] += float(t.get("pnl", 0) or 0)

    stats_by_market = {}
    for t in closed:
        mtype = t.get("market_type", "unknown")
        if mtype not in stats_by_market:
            stats_by_market[mtype] = {"wins": 0, "losses": 0, "pnl": 0}
        if t["result"] == "win":
            stats_by_market[mtype]["wins"] += 1
        elif t["result"] == "loss":
            stats_by_market[mtype]["losses"] += 1
        stats_by_market[mtype]["pnl"] += float(t.get("pnl", 0) or 0)

    return {
        "total_trades": len(trades),
        "open_trades": len(trades) - len(closed),
        "closed_trades": len(closed),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round(len(wins) / len(closed) * 100, 1) if closed else 0,
        "total_pnl": round(total_pnl, 2),
        "total_invested": round(total_invested, 2),
        "roi_pct": round(total_pnl / total_invested * 100, 1) if total_invested > 0 else 0,
        "avg_pnl_per_trade": round(total_pnl / len(closed), 4) if closed else 0,
        "by_strategy": stats_by_strategy,
        "by_market_type": stats_by_market,
    }


# ── 5.6 Pretty-print statistics ─────────────────────────────────────

def print_stats():
    s = get_stats()

    print(f"\n{'='*50}")
    print(f"  TRADE PERFORMANCE")
    print(f"{'='*50}")
    print(f"  Total trades: {s['total_trades']}  (open: {s['open_trades']})")
    print(f"  Closed: {s['closed_trades']}  |  Wins: {s.get('wins', 0)}  |  Losses: {s.get('losses', 0)}")

    if s["closed_trades"] > 0:
        print(f"  Win rate: {s['win_rate']}%")
        print(f"  Total P&L: ${s['total_pnl']:.2f}")
        print(f"  ROI: {s['roi_pct']:.1f}%")
        print(f"  Avg P&L/trade: ${s['avg_pnl_per_trade']:.4f}")

        if s.get("by_strategy"):
            print(f"\n  By Strategy:")
            for strat, data in s["by_strategy"].items():
                total = data["wins"] + data["losses"]
                wr = round(data["wins"] / total * 100, 1) if total > 0 else 0
                print(f"    {strat}: {data['wins']}W/{data['losses']}L "
                      f"({wr}%) | P&L: ${data['pnl']:.2f}")

        if s.get("by_market_type"):
            print(f"\n  By Market Type:")
            for mt, data in s["by_market_type"].items():
                total = data["wins"] + data["losses"]
                wr = round(data["wins"] / total * 100, 1) if total > 0 else 0
                print(f"    {mt}: {data['wins']}W/{data['losses']}L "
                      f"({wr}%) | P&L: ${data['pnl']:.2f}")


# ── 5.7 Run: python trade_logger.py (demo) ──────────────────────────

if __name__ == "__main__":
    log_trade({
        "market_type": "7d",
        "side": "YES",
        "strategy": "structure",
        "ranges": "200-224, 225-249",
        "entry_cost": "0.50",
        "daily_rate_at_entry": "34.2",
        "phase_at_entry": "normal",
        "days_elapsed_at_entry": "2",
    })

    update_trade(
        get_all_trades()[-1]["id"],
        {"result": "win", "pnl": "0.50", "tweet_count": "231", "exit_price": "1.0"},
    )

    print_stats()
