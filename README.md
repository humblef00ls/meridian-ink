# Meridian

An hourly, 800 × 480 monochrome edition for a three-button e-paper display.
Seven desks cover the wire, AI capabilities, markets, conflict, trade, India and Cuba.
The date follows Pacific time. The battery gauge is drawn locally by the reader.

[Latest display packet](https://raw.githubusercontent.com/humblef00ls/meridian-ink/edition/edition.mw) · [Hourly builds](https://github.com/humblef00ls/meridian-ink/actions)

GitHub Actions requests a build at seven minutes past the hour. Scheduling and CDN propagation can lag.
The edition branch holds only the latest successful MW01 packet. Its 12-byte header contains the magic, Unix timestamp and unpacked length, followed by zlib-compressed navigation and 1-bit frames.
The reader checks at startup and at half past the hour. Older editions stay on the screen during outages.

THE EDITION
Wire reserves three slots for AI, two for conflict and one each for markets,
trade and India when available. The lead is chosen by relevance. The remaining
stories run newest first. Black topic labels mark publication within the last
hour at edition time. News is drawn from public RSS and Atom feeds in news.py.
Ranking uses keywords, source diversity, topic, freshness and headline overlap.
Feed count means feeds contributing eligible reports before deduplication.
The original publisher supplies headlines and available excerpts. Desk labels,
matching and approximate region markers are automated and can be wrong.
Story dates and the masthead update date use US Pacific time. Market and
chart dates use the source series. The clock is omitted on all screens.

Frontier uses four indicators. Charts include numeric y-axis ticks. Small
market charts label highs and lows. Larger plots also label the midpoint.
Record series use actual dates since 2023. Market sparklines use sessions.
- Token volume measures daily activity for OpenRouter's top 50 via
  Interconnects. T means trillion tokens. The change compares adjacent weeks.
- ECI is the highest Epoch Capabilities Index score by release date. The
  annual change compares that value with the best available by release date
  365 days earlier, both in the current dataset. ECI is a relative scale.
  Credit to Epoch AI, Capabilities & benchmarking, CC BY 4.0. Meridian
  transforms model estimates into a dated cumulative record and change.
- Task horizon is human expert time on METR TH 1.1 tasks at an estimated
  50% chance of success. The detail shows the same model at 80% when
  available. These are estimated from the same curve. Hours and minutes
  are human-equivalent work. Uncertainty is especially high above 16 hours.
- Training compute shows the highest estimated training FLOP from Epoch AI’s
  frontier dataset. The axis uses a logarithmic scale. Model dates are
  release dates and can lag current news.
https://dashboard.interconnects.ai/
https://epoch.ai/data/eci-documentation
https://epoch.ai/benchmarks/use-this-data
https://creativecommons.org/licenses/by/4.0/
https://metr.org/time-horizons/
https://epoch.ai/data/ai-models

Markets uses Yahoo Finance chart data. Quotes can lag, include an unfinished
session and have different as-of times. Changes compare the last reading with
1, 5 or 20 prior sessions. For US 10Y these are relative changes in yield.
Chips is the PHLX Semiconductor Index. Cargo is the SEA ETF proxy. Conflict,
Trade, India and Cuba pair reports with related market series. Regional dots
indicate places mentioned, not operational locations.

Cartography uses Natural Earth outlines. IBM Plex Sans, IBM Plex Mono, Inter
and Source Serif 4 licenses are in assets/.
