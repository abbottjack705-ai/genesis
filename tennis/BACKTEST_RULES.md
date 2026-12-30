# Backtest on past odds: marks

Written 30 December 2026, 04:50 UTC, before any past price for these markets was compared with a forecast or a result. The owner asked to be able
"to backtest and prove models substantially".

## The past odds (public, keyless, nothing signed up for; kept outside this repository)
| Source | What it gives | Markets | From |
|---|---|---|---|
| Kalshi | the real buying and selling price every minute | first set, total games, games handicap, a few aces and total sets, winner | winner 2025, others January to August 2026 on |
| Polymarket | every trade that was made: time, price, size, buy or sell (nothing about who) | first set, first-set games, total games, total sets, set handicap, games handicap, winner | January 2026 on |

Neither can be used from the UK. A win here would prove **the forecasts**, not that this owner could have taken the bets.

## Two periods, one of them shut
- **Open: matches starting before 1 September 2026.** For learning which markets, how much value to ask for, how far to trust each side. Anything may be tried; everything tried is written in EXPERIMENTS.md.
- **Shut: matches starting from 1 September 2026.** Scored **once** for each market, with everything fixed first. No result from it is read before then.

## What counts as a price we could have had
- *Kalshi*: the asking price standing 10 minutes before the listed start (none later than that), plus its fee of 7% x price x (1 - price). The other side of a yes is a no at 1 - bid.
- *Polymarket*: the last trade between 6 hours and 5 minutes before the start **in which somebody bought that outcome** (or sold the opposite one), at that price plus its fee where one was charged. A trade that happened proves the price was there, not that more could be had at it.
- Best of three only. One bet for each match and market: the one with most value.

## Our side of it
The forecast made only from earlier seasons, resting on Pinnacle's winner price in two ways, always shown together:
- **strict**: Pinnacle's *first* price of the match. It was known long before, so nothing leaks. This is the version that counts.
- *late*: Pinnacle's *last* price. It may have been set a few minutes after the price we "bet" at, which flatters us. For information.

## Marks, for each market and venue, on the shut period
| Mark | Holds if |
|---|---|
| **K knows more** | our log loss is below that of the venue's own middle price (for Polymarket its last trade) on the same matches, whole 95% range on our side |
| **M money** | return after fees above zero, whole **99%** range (99 and not 95 because about ten markets are tested at once), at least 150 bets |
| **C calm** | the return is above zero in both halves of the shut period |

All three: "proved on past odds", still paper until live bets agree. K alone: the forecast is good, the market is too dear. M without K: luck until shown otherwise.
Neither: that market is watched, not bet. Ranges draw whole weeks. Fewer than 150 bets: "not enough", never "nearly".
