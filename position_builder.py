# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BLOCK 4: position_builder.py — Position Builder
#
# The strategy implemented in code. Three position types:
#
# 1. YES structures — buy YES on several adjacent ranges.
#    If the final count lands in any of them — you profit.
#    Rule: total cost < 90 cents.
#
# 2. NO outside forecast — bet NO on ranges the count
#    will definitely surpass or never reach.
#
# 3. Corridor NO — bet NO on a narrow range in the middle.
#    You win if the count goes below OR above.
#    You only lose if it lands exactly in the corridor.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

from itertools import combinations
from config import MAX_STRUCTURE_COST, HARD_MAX_COST, ANOMALY_LOW, ANOMALY_HIGH_DAILY


# ── 4.1 YES structures: combinations of adjacent ranges ─────────────
# Iterate all possible combinations of 2 to 5 adjacent ranges.
# Check contiguity (each next range starts where the previous ended)
# and total cost.
#
# Example: YES on 200-224 (22c) + YES on 225-249 (28c) = 50c.
# If Musk posts 200 to 249 tweets — you receive $1 for 50c.

def build_yes_structures(
    markets: list,
    max_cost: float = MAX_STRUCTURE_COST,
    min_ranges: int = 2,
    max_ranges: int = 5,
) -> list:
    markets = sorted(markets, key=lambda m: m["range_low"])
    structures = []

    for size in range(min_ranges, min(max_ranges + 1, len(markets) + 1)):
        for start_idx in range(len(markets) - size + 1):
            group = markets[start_idx : start_idx + size]

            is_contiguous = True
            for i in range(1, len(group)):
                if group[i]["range_low"] != group[i - 1]["range_high"] + 1:
                    is_contiguous = False
                    break

            if not is_contiguous:
                continue

            if group[0]["range_low"] < ANOMALY_LOW:
                continue
            if any(m["range_high"] > ANOMALY_HIGH_DAILY * 7 for m in group):
                continue

            total_cost = sum(m.get("yes_price", 0) or 0 for m in group)

            if total_cost > max_cost:
                continue

            coverage_low = group[0]["range_low"]
            coverage_high = group[-1]["range_high"]

            structures.append({
                "ranges": [(m["range_low"], m["range_high"]) for m in group],
                "slugs": [m["slug"] for m in group],
                "coverage": f"{coverage_low}-{coverage_high}",
                "coverage_low": coverage_low,
                "coverage_high": coverage_high,
                "total_cost": round(total_cost, 4),
                "potential_profit": round(1 - total_cost, 4),
                "roi_pct": round((1 - total_cost) / total_cost * 100, 1) if total_cost > 0 else 0,
                "num_ranges": size,
                "individual_costs": [
                    round(m.get("yes_price", 0) or 0, 4) for m in group
                ],
            })

    structures.sort(key=lambda s: s["potential_profit"], reverse=True)
    return structures


# ── 4.2 NO outside forecast ─────────────────────────────────────────
# If the forecast is 200-260, then range 150-174 will definitely
# be surpassed, and 300-349 will never be reached.
# NO on both = near-guaranteed profit for cheap cents.

def build_no_structures(
    markets: list,
    forecast_low: int,
    forecast_high: int,
    max_cost: float = 0.50,
) -> list:
    structures = []

    for m in markets:
        no_price = m.get("no_price", 0) or 0
        if no_price > max_cost or no_price < 0.05:
            continue

        low, high = m["range_low"], m["range_high"]

        if high < forecast_low:
            structures.append({
                "type": "NO",
                "range": f"{low}-{high}",
                "range_low": low,
                "range_high": high,
                "reason": "Count will likely exceed this range",
                "cost": round(no_price, 4),
                "profit": round(1 - no_price, 4),
                "roi_pct": round((1 - no_price) / no_price * 100, 1),
                "slug": m["slug"],
            })

        elif low > forecast_high:
            structures.append({
                "type": "NO",
                "range": f"{low}-{high}",
                "range_low": low,
                "range_high": high,
                "reason": "Count will likely not reach this range",
                "cost": round(no_price, 4),
                "profit": round(1 - no_price, 4),
                "roi_pct": round((1 - no_price) / no_price * 100, 1),
                "slug": m["slug"],
            })

    structures.sort(key=lambda s: s["roi_pct"], reverse=True)
    return structures


# ── 4.3 Corridor NO — the "wins both ways" tactic ───────────────────
# Midweek, Musk has 12 tweets. You bet NO on the 26-30 range.
# If he "cools down" and doesn't reach 26 — you win.
# If he "catches a wave" and flies past 30 — you also win.
# You only lose if he lands exactly in 26-30.
# With Musk's wave-like activity, that's less likely than it seems.

def build_corridor_no(
    markets: list,
    current_count: int,
    daily_rate: float,
    days_remaining: float,
) -> list:
    projected = current_count + daily_rate * days_remaining
    corridor_plays = []

    for m in markets:
        no_price = m.get("no_price", 0) or 0
        low, high = m["range_low"], m["range_high"]
        width = high - low

        if not (projected * 0.7 < (low + high) / 2 < projected * 1.3):
            continue

        if width > daily_rate * 3:
            continue

        if no_price < 0.10 or no_price > 0.70:
            continue

        range_center = (low + high) / 2
        distance = abs(range_center - projected)
        spread = daily_rate * days_remaining * 0.5

        if spread > 0:
            p_miss = 1 - (width / (2 * spread))
            p_miss = max(0.3, min(0.95, p_miss))
        else:
            p_miss = 0.5

        edge = p_miss - no_price

        if edge > 0.02:
            corridor_plays.append({
                "type": "CORRIDOR_NO",
                "range": f"{low}-{high}",
                "range_low": low,
                "range_high": high,
                "cost": round(no_price, 4),
                "profit": round(1 - no_price, 4),
                "est_win_prob": round(p_miss, 3),
                "edge": round(edge, 4),
                "slug": m["slug"],
            })

    corridor_plays.sort(key=lambda x: x["edge"], reverse=True)
    return corridor_plays


# ── 4.4 Formatted position report ───────────────────────────────────
# Pretty-prints all discovered opportunities to the terminal.

def format_position_report(
    yes_structures: list,
    no_structures: list,
    corridor_plays: list,
    top_n: int = 5,
) -> str:
    lines = []

    lines.append("=" * 60)
    lines.append("  POSITION BUILDER REPORT")
    lines.append("=" * 60)

    lines.append(f"\n  TOP {top_n} YES STRUCTURES (budget <= {MAX_STRUCTURE_COST*100:.0f}c)")
    lines.append(f"  {'Coverage':<18} {'Cost':<10} {'Profit':<10} {'ROI':<10} {'Ranges'}")
    lines.append(f"  {'-'*65}")
    for s in yes_structures[:top_n]:
        costs_str = " + ".join(f"{c*100:.1f}c" for c in s["individual_costs"])
        lines.append(
            f"  {s['coverage']:<18} {s['total_cost']*100:.1f}c{'':<6} "
            f"{s['potential_profit']*100:.1f}c{'':<6} {s['roi_pct']:.0f}%{'':<6} "
            f"[{costs_str}]"
        )

    if no_structures:
        lines.append(f"\n  TOP {top_n} NO BETS (outside forecast)")
        lines.append(f"  {'Range':<18} {'Cost':<10} {'Profit':<10} {'ROI':<10} {'Reason'}")
        lines.append(f"  {'-'*65}")
        for s in no_structures[:top_n]:
            lines.append(
                f"  {s['range']:<18} {s['cost']*100:.1f}c{'':<6} "
                f"{s['profit']*100:.1f}c{'':<6} {s['roi_pct']:.0f}%{'':<6} "
                f"{s['reason'][:30]}"
            )

    if corridor_plays:
        lines.append(f"\n  CORRIDOR NO PLAYS ('wins both ways')")
        lines.append(f"  {'Range':<18} {'Cost':<10} {'Win%':<10} {'Edge':<10} {'Profit'}")
        lines.append(f"  {'-'*55}")
        for p in corridor_plays[:top_n]:
            lines.append(
                f"  {p['range']:<18} {p['cost']*100:.1f}c{'':<6} "
                f"{p['est_win_prob']*100:.0f}%{'':<6} {p['edge']*100:.1f}c{'':<6} "
                f"{p['profit']*100:.1f}c"
            )

    return "\n".join(lines)


# ── 4.5 Run: python position_builder.py (demo) ──────────────────────

if __name__ == "__main__":
    sample_markets = [
        {"range_low": 0, "range_high": 149, "yes_price": 0.02, "no_price": 0.98, "slug": "0-149"},
        {"range_low": 150, "range_high": 174, "yes_price": 0.05, "no_price": 0.95, "slug": "150-174"},
        {"range_low": 175, "range_high": 199, "yes_price": 0.12, "no_price": 0.88, "slug": "175-199"},
        {"range_low": 200, "range_high": 224, "yes_price": 0.22, "no_price": 0.78, "slug": "200-224"},
        {"range_low": 225, "range_high": 249, "yes_price": 0.28, "no_price": 0.72, "slug": "225-249"},
        {"range_low": 250, "range_high": 274, "yes_price": 0.18, "no_price": 0.82, "slug": "250-274"},
        {"range_low": 275, "range_high": 299, "yes_price": 0.08, "no_price": 0.92, "slug": "275-299"},
        {"range_low": 300, "range_high": 349, "yes_price": 0.04, "no_price": 0.96, "slug": "300-349"},
        {"range_low": 350, "range_high": 9999, "yes_price": 0.01, "no_price": 0.99, "slug": "350+"},
    ]

    yes_structs = build_yes_structures(sample_markets)
    no_structs = build_no_structures(sample_markets, forecast_low=200, forecast_high=260)
    corridor = build_corridor_no(sample_markets, current_count=100, daily_rate=34, days_remaining=4)

    report = format_position_report(yes_structs, no_structs, corridor)
    print(report)
