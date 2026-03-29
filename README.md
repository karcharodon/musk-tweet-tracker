# Musk Tweet Tracker — Polymarket Automation

Automated toolkit for trading Elon Musk tweet count markets on [Polymarket](https://polymarket.com).

Fetches live data from [xtracker.io](https://www.xtracker.io) (official resolution source) and Polymarket API, analyzes tweet patterns, forecasts totals, and builds optimal position structures.

## How It Works

Polymarket hosts prediction markets on how many times Musk will tweet over a given period (2-day and 7-day windows). The market is split into ranges (e.g. "201-225 tweets"). You build a structure of positions across ranges — if the actual count lands within your coverage, you profit.

This toolkit automates the analysis:

1. **Data collection** — scrapes xtracker.io for current post counter and pace
2. **Wave detection** — identifies if Musk is in a high-activity wave, calm phase, or normal mode
3. **Forecasting** — blends current pace with historical averages to project total tweets
4. **Position building** — finds optimal YES structures under budget, NO bets outside forecast, and corridor NO plays
5. **Trade logging** — CSV journal with performance analytics

## Project Structure

```
config.py              — Configuration and constants
polymarket_client.py   — Polymarket API client (Gamma + CLOB)
tweet_tracker.py       — xtracker.io scraper with local history
analyzer.py            — Statistical analysis: rolling avg, wave detection, forecast
position_builder.py    — Position structure optimizer
trade_logger.py        — CSV trade journal with analytics
main.py                — CLI dashboard tying everything together
```

## Quick Start

```bash
pip install -r requirements.txt
python main.py
```

### Modes

```bash
python main.py              # Full dashboard
python main.py --monitor    # Continuous monitoring (every 30 min)
python main.py --stats      # Trade performance stats only
```

## Strategy Rules (encoded in config)

- Structure cost under **90 cents** (93c hard max)
- **Limit orders only** — don't hit the market
- Skip **anomaly ranges** (< 5 tweets/week or > 80/day)
- Wait **1-2 days** before entering — watch the pace first
- **Corridor NO** tactic: bet NO on a narrow mid-range — wins if count goes below OR above

## API Reference

| API | Base URL | Auth |
|-----|----------|------|
| Gamma (market discovery) | `https://gamma-api.polymarket.com` | None |
| CLOB (prices, orderbooks) | `https://clob.polymarket.com` | None |
| xtracker (tweet counter) | `https://www.xtracker.io` | None |

## Requirements

- Python 3.8+
- `requests`, `numpy`, `pandas`, `tabulate`
- Optional: `scipy` (for normal distribution range scoring)

## License

MIT
