# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BLOCK 3: analyzer.py — Statistical Analysis
#
# The mathematical core of the strategy.
# Three forecast factors: average pace, wave phase, momentum.
#
# Musk tweets in waves: a couple of days at 3-5, then a spike to 15-20.
# This module detects the current phase
# and builds a forecast for the remaining market period.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

import numpy as np
from datetime import datetime, timedelta
from config import ROLLING_WINDOW_DAYS, WAVE_THRESHOLD_MULTIPLIER


# ── 3.1 Rolling average ─────────────────────────────────────────────
# The basic indicator. Take the last N days and compute the mean.
# This number alone gives you a baseline for the forecast.

def rolling_average(daily_counts: list, window: int = ROLLING_WINDOW_DAYS) -> float:
    if not daily_counts:
        return 0.0
    recent = daily_counts[-window:]
    return np.mean(recent)


# ── 3.2 Wave phase detector ─────────────────────────────────────────
# Detects whether Musk is in a "wave" (active posting),
# "calm" (quiet period), or normal mode.
#
# wave   — recent avg > overall avg * 1.5
# calm   — recent avg < overall avg * 0.7
# normal — everything in between
#
# Also computes linear trend (slope) and confidence score.

def detect_wave_phase(daily_counts: list, window: int = 7) -> dict:
    if len(daily_counts) < 3:
        return {"phase": "unknown", "trend": 0, "confidence": 0}

    recent = daily_counts[-window:] if len(daily_counts) >= window else daily_counts
    avg = np.mean(recent)
    overall_avg = np.mean(daily_counts)

    is_wave = avg > overall_avg * WAVE_THRESHOLD_MULTIPLIER

    if len(recent) >= 3:
        x = np.arange(len(recent))
        slope = np.polyfit(x, recent, 1)[0]
    else:
        slope = 0

    if is_wave:
        phase = "wave"
    elif avg < overall_avg * 0.7:
        phase = "calm"
    else:
        phase = "normal"

    std = np.std(recent) if len(recent) > 1 else 0
    cv = std / avg if avg > 0 else 1
    confidence = max(0, min(1, 1 - cv))

    return {
        "phase": phase,
        "trend": round(slope, 2),
        "avg_recent": round(avg, 1),
        "avg_overall": round(overall_avg, 1),
        "confidence": round(confidence, 2),
    }


# ── 3.3 Forecast total tweet count ──────────────────────────────────
# Blended forecast: the more days elapsed, the more weight
# goes to the actual pace and less to the historical average.
#
# Confidence interval: empirically, Musk's daily tweet std
# is ~35% of the mean. Multiply by sqrt(days remaining).

def forecast_range(
    current_count: int,
    days_elapsed: float,
    total_days: int,
    daily_avg: float,
) -> dict:
    days_remaining = total_days - days_elapsed

    if days_elapsed > 0:
        current_pace = current_count / days_elapsed
        weight_actual = min(days_elapsed / total_days, 0.8)
        blended_rate = current_pace * weight_actual + daily_avg * (1 - weight_actual)
    else:
        blended_rate = daily_avg
        current_pace = daily_avg

    projected_total = current_count + blended_rate * days_remaining

    std_daily = daily_avg * 0.35
    std_total = std_daily * np.sqrt(days_remaining)

    return {
        "projected_total": round(projected_total),
        "low_estimate": round(projected_total - 1.5 * std_total),
        "high_estimate": round(projected_total + 1.5 * std_total),
        "current_pace": round(current_pace, 1),
        "blended_rate": round(blended_rate, 1),
        "days_remaining": round(days_remaining, 1),
        "confidence_width": round(3 * std_total),
    }


# ── 3.4 Score ranges via normal distribution ────────────────────────
# For each range, compute P(landing) using a normal distribution
# with mu = projected_total and sigma from the confidence interval.
# Edge = our estimated probability minus the market price.

def score_ranges(markets: list, forecast: dict) -> list:
    from scipy.stats import norm

    mu = forecast["projected_total"]
    sigma = forecast["confidence_width"] / 3

    if sigma < 1:
        sigma = 1

    scored = []
    for m in markets:
        low = m["range_low"]
        high = min(m["range_high"], mu + 5 * sigma)

        prob = norm.cdf(high + 0.5, mu, sigma) - norm.cdf(low - 0.5, mu, sigma)

        yes_price = m.get("yes_price", 0) or 0
        no_price = m.get("no_price", 0) or 0

        edge_yes = prob - yes_price
        edge_no = (1 - prob) - no_price

        scored.append({
            **m,
            "est_probability": round(prob, 4),
            "edge_yes": round(edge_yes, 4),
            "edge_no": round(edge_no, 4),
            "best_side": "YES" if edge_yes > edge_no else "NO",
            "best_edge": round(max(edge_yes, edge_no), 4),
        })

    scored.sort(key=lambda x: x["best_edge"], reverse=True)
    return scored


# ── 3.5 NO corridor: find ranges the count will pass through ────────
# Bet NO on a range that the current pace has already surpassed
# or will never reach. The "wins both ways" tactic.

def find_no_corridor_plays(
    markets: list,
    current_count: int,
    days_remaining: float,
    daily_rate: float,
) -> list:
    projected_min = current_count + daily_rate * 0.3 * days_remaining
    projected_max = current_count + daily_rate * 2.0 * days_remaining

    plays = []
    for m in markets:
        low, high = m["range_low"], m["range_high"]
        no_price = m.get("no_price", 0) or 0

        range_width = high - low
        is_narrow = range_width <= daily_rate * 2

        below_projection = high < projected_min
        above_projection = low > projected_max

        if (below_projection or above_projection) and no_price < 0.85:
            plays.append({
                **m,
                "reason": "below_pace" if below_projection else "above_pace",
                "no_cost": no_price,
                "profit_if_win": round(1 - no_price, 4),
            })
        elif is_narrow and 0.15 < no_price < 0.80:
            plays.append({
                **m,
                "reason": "narrow_corridor",
                "no_cost": no_price,
                "profit_if_win": round(1 - no_price, 4),
            })

    plays.sort(key=lambda x: x["profit_if_win"], reverse=True)
    return plays


# ── 3.6 Run: python analyzer.py (demo with synthetic data) ──────────

if __name__ == "__main__":
    daily = [32, 28, 45, 12, 38, 41, 35, 22, 50, 30, 33, 27, 44, 36]

    print("=== 3.2 Wave Detection ===")
    wave = detect_wave_phase(daily)
    print(f"Phase: {wave['phase']}")
    print(f"Trend: {wave['trend']:+.1f} tweets/day")
    print(f"Recent avg: {wave['avg_recent']} | Overall avg: {wave['avg_overall']}")
    print(f"Confidence: {wave['confidence']}")

    print("\n=== 3.3 Forecast (7-day market, day 3) ===")
    fc = forecast_range(
        current_count=95,
        days_elapsed=3,
        total_days=7,
        daily_avg=rolling_average(daily),
    )
    print(f"Projected total: {fc['projected_total']}")
    print(f"Range: {fc['low_estimate']} - {fc['high_estimate']}")
    print(f"Current pace: {fc['current_pace']}/day")
    print(f"Blended rate: {fc['blended_rate']}/day")
    print(f"Days remaining: {fc['days_remaining']}")
