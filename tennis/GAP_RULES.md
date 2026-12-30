# Test of the GAP rule on past matches

Written 30 December 2026, before any past Kalshi price was matched to a result. The rule has been placing paper bets live since
29 December without a test on the past. This is that test, late but before a single bet has settled.

## Why it should work, if it does
Pinnacle takes large bets from people who know what they are doing, so its last price is the best public estimate there is. Kalshi's price is
set by its own customers. When Kalshi pays clearly more than Pinnacle's fair chance, after fees, Pinnacle should be the one that is right.
**Why it may not:** an exchange can be as sharp as Pinnacle, or know something sooner. Then the gap is Pinnacle being late, and the bet is bad.

## The data
Kalshi match-winner markets (tour, Challenger, ITF; men and women) that also have a Pinnacle last price and a start time in our table. A
random draw (seed 5) of 1,600 main-tour, 400 Challenger and 400 ITF matches: Kalshi answers about one question a second. If that gives fewer
than 150 bets, the draw goes on in the same random order until it does, and only then are results looked at. Kalshi's own buying and selling prices minute by minute, the last at or
before **10 minutes before the listed start**. Fee .07 x p x (1-p). Odds 1.20 to 5.00. Both sides of a match may be looked at, one bet at most.
A bet needs a value of 2% or more against Pinnacle's fair last price, and no more than 15%, exactly as live. Walkovers are left out.

## The trap
Pinnacle's last price may have been taken *after* the Kalshi price, for example when the match started late. It would then know more, and
the rule would look better than it is. So a failure here is final, and a pass is not proof. Two guards:
- how far the two prices are apart at each distance from the start is measured first, without looking at any result;
- mark G3 uses only matches whose Pinnacle price hardly moved from first to last, where being later is worth nothing.

## Marks
| Mark | Holds if |
|---|---|
| G1 money | whole range of the return above zero, at least 150 bets |
| G2 who is right | on all matches together, Pinnacle's last price has a lower log loss than Kalshi's middle price, whole range |
| G3 not just later | the return is above zero with only matches whose Pinnacle price moved less than 0.10 log-odds from first to last, at least 100 bets |

All three: GAP keeps its place and stays "to be proved live". G1 or G2 clearly the wrong way round (whole range below zero): GAP bets are
moved to a watch-only list. Anything between: GAP stays on paper, marked **not proved on the past**, and nothing is claimed for it.
Ranges are 95%, drawing whole weeks. Levels are shown and are not extra chances to pass. Smarkets has no public past prices, so the UK
version can only be proved live.

## Added 30 December 2026, 05:43 UTC, before any Kalshi result was read: the ITF question
On Polymarket (`results/backtest/`) the rule returned -1.4% on 244 bets in the shut period and +1.3% on 716 before it: not proved. By level, only ITF paid in both periods (+15.2% on 119,
+11.3% on 83). Two reasons to doubt it: it was found by looking at five levels, and almost all of it is where Pinnacle's price moved (+25.9% on 92; +3.3% on 110 where it hardly moved), which
is the trap named above. Four of the seven live bets are ITF, so it gets one test of its own on a venue not yet read:

- Kalshi's ITF matches in the same random order (seed 5), 5,000 of them, same price time, fees, value and odds as the main test.
- **I1**: at least 100 bets where Pinnacle's price moved less than 0.10 log-odds, and their return above zero, whole 95% range.
- **I2**: the return on all ITF bets above zero, whole 95% range.
- I1 and I2: "the best lead, to be proved live". I2 without I1: the trap, not an edge. Neither: the ITF idea is dropped. The main test and its marks do not change, and are read first.
