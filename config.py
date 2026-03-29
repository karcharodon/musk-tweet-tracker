# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# BLOCK 0: config.py — Project Configuration
#
# All settings in one place. No API keys needed —
# Polymarket and xtracker.io are fully public.
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# ── 0.1 API endpoints ───────────────────────────────────────────────
# Gamma API — market and event discovery (no authentication)
# CLOB API  — prices, orderbooks, history
# xtracker  — official Polymarket resolution source for tweet counts

POLYMARKET_GAMMA_API = "https://gamma-api.polymarket.com"
POLYMARKET_CLOB_API = "https://clob.polymarket.com"
XTRACKER_URL = "https://www.xtracker.io"

# ── 0.2 Position building rules ─────────────────────────────────────
# Structure cost must not exceed 90 cents.
# 93 cents is the absolute ceiling. This leaves room to exit at breakeven.

MAX_STRUCTURE_COST = 0.90
HARD_MAX_COST = 0.93
MIN_EDGE_THRESHOLD = 0.05

# ── 0.3 Tweet analysis parameters ───────────────────────────────────
# 14-day rolling average. Wave threshold is 1.5x the mean.

ROLLING_WINDOW_DAYS = 14
WAVE_THRESHOLD_MULTIPLIER = 1.5

# ── 0.4 Anomalies — skip these ranges ───────────────────────────────
# Fewer than 5 tweets in 7 days or more than 80 per day are anomalies.
# The profit looks fat on paper, but the probability is extremely low.

ANOMALY_LOW = 5
ANOMALY_HIGH_DAILY = 80

# ── 0.5 Trade journal ───────────────────────────────────────────────

TRADES_CSV = "trades.csv"
