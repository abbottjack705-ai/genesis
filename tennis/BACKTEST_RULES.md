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

## Added 30 December 2026, 05:08 UTC (commit 8507789; the shut period was opened at 05:09): the choices, fixed before the shut period is opened
The open period on Polymarket has been studied (all of it in `EXPERIMENTS.md`). No result from 1 September on has been read, on any venue.

- **One way of choosing bets for every market and both venues: our raw *strict* chance, value from 2% to 15% after fees, odds 1.20 to 5.00.** Mixing our
  chance with the venue's was tried three ways on the open period and did not pay better, so it is not used. No level, line, month or price age is left out,
  although some looked worse: leaving out what lost is how a backtest fools its maker.
- Total sets and set handicap are scored too, though the open period already says they lose. They were not improved, so they are expected to fail.
- The desk's own bar for these markets is 8%, not 2%. The 8% result is shown beside the mark as information; there will be too few bets to judge it.
- Kalshi is scored by the same code when its download is complete. Nothing about the method changes after Polymarket's result has been seen.
- A family with fewer than 60 lines is not scored.

**The match winner on Polymarket** (about 31,000 matches, trades still being fetched, none compared with a result yet):
- *Ours*: the winner chance of the finished model resting on Pinnacle's **first** price (`final` in the locked exam: taught on seasons before 2025). Marks K, M and C as above.
- *GAP, a second venue*: the live rule. Pinnacle's fair **last** price against the last Polymarket trade that bought that side, no older than 30 minutes at 5 minutes before
  the start, 2% to 15%, odds 1.20 to 5.00. Marks G1, G2 and G3 of `GAP_RULES.md` unchanged, on the shut period, with its consequence: if both venues say the same, that settles it.
  If they differ, GAP is "not proved on the past". The same trap applies: Pinnacle's last price may be the later one, so a pass is not proof.

## Added 30 December 2026, 05:57 UTC, before any Kalshi result was read: order of the Kalshi download
Kalshi allows about 80 of these questions a minute, shared with others. Every line of the **shut period** is fetched first (about 5,850 left), then the open period. The choices are already
fixed, so the open period on Kalshi is not needed to make any. Kalshi's shut period is scored once, when **all** of its lines are in, not before. How many bets there would be was counted beforehand, without results
(`work/bt_k0.py`): enough for total games and first set, about 180 for the handicap.
