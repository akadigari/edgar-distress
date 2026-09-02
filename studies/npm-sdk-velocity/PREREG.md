# npm SDK download velocity → usage-revenue nowcast: pre-registered test

Registered 2026-09-01 BEFORE any data analysis. All results reported; no new
thresholds after seeing outcomes.

## Hypothesis

Growth acceleration in downloads of a company's monetized client SDK leads its
usage-based revenue, and therefore its earnings surprise and post-earnings
return, by roughly one quarter. Downloads are a demand/consumption proxy, not
sentiment.

## Universe (fixed ex-ante; package → ticker)

| Ticker | Package(s) (summed) | Note |
|---|---|---|
| DDOG | dd-trace | official Node APM client |
| MDB  | mongodb + mongoose | official driver + dominant ODM |
| TWLO | twilio | official SDK |
| ESTC | @elastic/elasticsearch + elasticsearch | package renamed ~2019 — sum both (title-split lesson from the Wikipedia signal) |
| NET  | wrangler + @cloudflare/workers-types | Workers CLI + types |
| SNOW | snowflake-sdk | official Node driver |
| FSLY | @fastly/js-compute | partial history only (2022+) |

AWS-SDK (aws-sdk + @aws-sdk/client-s3) fetched as a DIVERSIFIED CONTROL — a
mega-cap (AMZN) where SDK velocity should NOT predict much; used as a sanity
check, not a tradeable.

## Data

- Downloads: `https://api.npmjs.org/downloads/range/{start}:{end}/{package}`
  (18-month windows, keyless, daily counts; scoped packages URL-encoded).
- Prices: Nasdaq API daily closes (split-adjusted), as validated previously.
- Earnings dates: SEC EDGAR `https://data.sec.gov/submissions/CIK{10d}.json`
  (keyless, declared User-Agent), 8-K filings whose `items` include 2.02 =
  results announcements. Fallback recent quarters: Robinhood earnings tool.

## Signal (weekly, computed with a 3-day data lag)

- D28 = trailing 28-day download sum (ending lag day).
- YoYg = D28 / D28_one_year_earlier − 1  (deseasonalizes release cycles).
- ACCEL = YoYg − YoYg_91_days_earlier  (quarter-over-quarter change in growth).

## Tests (all reported)

1. **Event study (primary):** for every 8-K item-2.02 date from 2019-01-01,
   x = ACCEL 5 trading days before the announcement;
   y1 = close-to-close return from 2 days before to 5 days after;
   y2 = return from 5 days after to 65 days after (drift).
   Report pooled Spearman IC and per-ticker IC for y1 and y2, plus
   top-vs-bottom-tercile mean return spread.
2. **Continuous overlay (secondary):** weekly, long the top-2 ACCEL names
   (among those with YoYg > 0), equal-weight 10% positions, vs equal-weight
   universe basket and vs QQQ-proxy (use SPY, already fetched).
3. **Control:** same event study on AWS-SDK/AMZN — expect ≈ 0.

## Deployment gate (pre-committed)

Promote to a paper-bot sleeve ONLY if: pooled y1 Spearman IC ≥ 0.15 AND
per-ticker IC positive for ≥ 4 of 6 full-history tickers AND the tercile
spread is positive in both halves of the sample (2019-2022 / 2023-2026).
Otherwise: archive as research, keep logging monthly.

## Known limitations

- CI/mirror pollution in download counts (version bumps spike downloads).
- ~6 tickers → few independent events (~180 prints); IC noise is real.
- Free tiers mean adoption ≠ revenue for some names (NET especially).
- Survivorship: universe picked in 2026 from surviving usage-billed names.
