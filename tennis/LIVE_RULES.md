# What the live desk does, and why

Written 29 December 2026 after the exam and before the first live bet. `TEST_RULES.md` stays as it was locked. Changes are added
at the bottom with a date and never applied to bets already written.

| Rule | A bet is written when | Standing |
|---|---|---|
| **OPEN** | the desk caught a price within 3 hours of its going up, and our final chance makes it worth 2% or more | passed the exam at Pinnacle's own prices; small |
| **GAP** | another venue pays 2% or more above Pinnacle's fair chance after fees (3% on other markets with the same line at Pinnacle, 6% where only our table links them), and our view is not against it | arithmetic, not yet proved live. The only road to a bet the owner could take |
| **MODEL** | our view alone makes a price worth 3% (4% and 8% on other markets) | nothing proved on any past prices tried: watched, not bet, except first-set games at the exchanges (last entry below) |

- One unit, singles, odds 1.20 to 5.00, at least 20 in the venue's money on offer. The owner's own range, 1.50 to 2.50, is marked.
- At most one winner-type and one games-type bet for each match in each group: UK (Smarkets), Pinnacle, US (Kalshi and Polymarket).
- An edge above 15% is treated as a mistake, not a gift. More than 10 points from the market needs a researched reason.
- **ITF level: no bets on our own view**, because the exam said so. Forecasts are still written down, and GAP still counts.
- Best of five: winner only. 6-0 sets, odd or even: never. Set-one totals: only where Pinnacle quotes the same line.
- Exhibitions and UTR events: priced from the market only, never from our data. Unknown player or surface: no view.
- If the first price was not caught, our move away from the market is halved or quartered.
- Pinnacle has no public results, so its bets are settled from the score: the winner bet stands after one full set, everything
  unfinished is returned. That is our reading of common rules, not Pinnacle's own words. Exchanges settle their own bets.
- Fees: Smarkets 2% of winnings; Kalshi .07 x p x (1-p); Polymarket the rate in its own reply.

## Changes
- **30 December 2026, before any bet had settled.** The test against the closing price now uses true closing prices only: Pinnacle's, taken
  within 30 minutes of the start. Until now a price hours old (the computer had been off) would have counted as the close. Money results are
  not affected. A group also needs 250 bets with a true closing price, not only 250 settled bets, before it can be called good: stricter
  than `TEST_RULES.md`, never easier. No line of the ledger changes; both figures stay in it.
- **30 December 2026, 05:04 UTC (commit c6d65bd), before any bet had settled. The corrected models go live** (`mend.py`, `models/markets.json.gz`, proved by the marks in
  `MARKET_RULES.md`). For best-of-three matches between players we know, first set, total games, games handicap and first-set games now come from
  the engine plus its learnt correction. Where Pinnacle quotes a total, the total still agrees with Pinnacle exactly. Consequences: first-set
  games totals may be bet again (they passed the mark the plain engine failed); a games line outside 17.5 to 27.5, a handicap beyond 6.5 or a first-set
  line other than 8.5 to 12.5 is not bet on our table alone (`LINE_NOT_TESTED`). The value asked for is unchanged. Every such bet carries the
  model's name, so it can be counted apart. **No profit has been shown for any of them.** The plain chance is written beside the corrected one in every
  forecast, so live results judge between the two. Aces: fair odds on `paper/ACES.md`, never a bet, because no source here shows a price.
- **Same time, two faults mended.** (1) The sharp book takes a match down when play begins; the desk then believed Kalshi's start, sometimes hours
  late, and wrote forecasts from prices in play. A start named by the sharp book can now be changed only by the sharp book. (2) A slow round could write
  a line seconds after a start (forecasts 243, 244 and 261, up to half a minute; no bet). Nothing is written now once a match may have started, nor a bet on a price more than three
  minutes old. The old lines stay in the ledger; forecasts written after a start are never scored.
- **30 December 2026, 05:10 UTC, before any bet had settled. What failed the backtest is no longer bet there.** On Polymarket's own past prices our table did not beat the
  market for first set winner, total games, games handicap, total sets and set handicap (exact score is the same thing said differently). As `BACKTEST_RULES.md` said beforehand, those are
  now watched on Polymarket, not bet (`FAILED_THE_BACKTEST`), unless the sharp book quotes the very same line. First-set games stay on paper: the forecast beat the venue in both periods,
  the money is unproved. Smarkets has no public past prices, so nothing is known there; Kalshi's are still being collected.
- **30 December 2026, 05:43 UTC, before any bet had settled.** The match winner was scored on Polymarket's past prices: our own view (rules OPEN and MODEL) did worse than its price, so there it is watched, not bet.
  GAP is "not proved on the past" on Polymarket and stays on paper; Kalshi's result decides the rest.
- **30 December 2026, 06:02 UTC.** Every forecast that rests on Pinnacle now also holds `duel`: Pinnacle's own fair chance on its most even line for first set, total games, handicap and first-set games, beside ours made
  without seeing those prices. `paper/PAGE.md` scores them against results. It places no bet. It is there because it proves or disproves the models on every match, not only on the few we bet.
- **30 December 2026, 08:27 UTC, before any bet had settled. The watch list.** As `GAP_RULES.md` said beforehand, GAP is no longer bet anywhere: it lost 14.7% on 165 past bets at Kalshi, whole range below zero. Our own chances for the
  winner, first set, total games and handicap are not bet at Kalshi either, as at Polymarket. What would have been such a bet is written as `watch`: same facts, no stake, settled the same way, shown apart on the page and never in the betting
  totals. What may still be bet on paper: OPEN at Pinnacle, first-set games anywhere, and our own view (MODEL) where there are no past prices to test it: Smarkets and Pinnacle. The seven GAP bets already made stay in the ledger and settle as bets.
- **30 December 2026, 08:36 UTC, before any bet had settled. UK bookmakers join the desk** (`UK_RULES.md`, written before any of their prices was compared with Pinnacle's). Unibet, Ladbrokes and Matchbook are read each round beside Smarkets.
  New rule **UK**: Unibet or Ladbrokes pays 2% or more above Pinnacle's fair chance (3% on other lines Pinnacle quotes exactly) at two looks running, at least 4 minutes apart. It is GAP's idea at a bookmaker instead of an exchange, and GAP failed: a claim, not an edge,
  counted apart. One winner-type and one games-type bet for each match across all UK firms, at the best price. Our own view may be bet there as at Smarkets. Settled from the score. `paper/PAGE.md` shows each hour what a unit is worth at each UK firm.
- **30 December 2026, 08:44 UTC. The entry above never went live and is switched off.** The UK firms were read from the cloud for a few rounds of trying out, before anybody had read their terms. That was the wrong way round. Another session read them:
  Ladbrokes bans reading its site by program. Its reader is removed. Unibet and Matchbook are switched off until the owner has decided. The desk on the owner's computer never asked any of the three, and no bet at them is in the ledger. Rule UK stays written down for a source that may be used.
- **30 December 2026, 20:21 UTC, before any bet had settled. After the backtest on UK bookmakers' past prices** (`UK_BACKTEST_RULES.md`, `EXPERIMENTS.md`). (1) Where Pinnacle quotes the very line, its price is now our view for first set winner, total games,
  handicap and first-set games: ours added nothing to it on about 3,900 matches each. (2) Bets on our own view (MODEL) are watched, not made, everywhere, except first-set games at the exchanges. What may still be bet on paper: OPEN at Pinnacle, first-set games at the
  exchanges, and UK once there is a permitted source of UK prices. The bets already made stay and settle as bets. (3) A season file from Valuebetennis that ends earlier than the copy we had no longer wipes the newer days (`keep.py`): on 30 December it was published six days short,
  so that evening's learning went back to 23 December.
- **30 December 2026, 20:25 UTC. An exchange's own verdict settles its bets at once.** Until now a bet waited until the score was known too, and the score source had stopped at 23 December, so nothing had settled although the exchanges had spoken. Such bets are now written down
  as `settled`; the score, when it comes, still makes the `result` line that the forecasts are scored on. No bet is settled twice, and none by hand.

## 31 December 2026: rule LATE added
A new model, on trial, with its own rules, marks and stop: `LATE_RULES.md`. One forecast and at most one bet per group of sellers for each match, 30 to 3 minutes before the start. Counted apart: its bets are not in the totals of the other rules, and none of their marks change. No other rule was touched.
Also mended: a height outside 140 to 230 cm counts as unknown in the live models (one player's height was his date of birth).
- **31 December 2026, 14:06 UTC, before any bet of rule LATE. The UK record.** `UK_RECORD_RULES.md`: LATE's bets at firms open to the UK are a record of their own with a money mark (W1) and a stop (W2) of their own. Every LATE forecast now carries the lowest and highest odds at which either player would be a bet, for comparing
  by eye with any firm. No model, threshold or existing mark changed. Matchbook is named in LATE's list but is still switched off.
