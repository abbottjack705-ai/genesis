# Tennis test rules

Written 29 December 2026, before any 2025 or 2026 result was opened by this project. The code named in `LOCKED.json` is frozen
with this file. The exam is taken once. Whatever it says goes into `EXPERIMENTS.md`.

## What has already been seen, and how often
- Rating settings were chosen on 2016 to 2020.
- Everything else was worked out on 2021 to 2024. About **20 looks** were spent there on the "opening price" idea (the dry run of `exam.py`, `results/exam_dry.json`, is the last of them), so its
  2023-24 numbers are a clue and not proof.
- 2025 and 2026 were downloaded and checksummed. Nobody here has looked at a result in them.
  Earlier Genesis tennis work (a different model, unsaved) stopped at the same border.

## The idea, and why it should be true
A bookmaker's first price on a tennis match is one trader's or one program's opinion, put up at low limits. Money then
corrects it. There are about 60,000 matches a year with prices and most of them have no news, so the first price is often lazy
about things that can be known: surface-specific form, serve and return numbers, fatigue, and how the market itself has been
moving on a player. The **last** price has had those corrections, so we do not expect to beat it.

`final chance (log-odds) = first price + half of the move we expect + half of what results say the price still gets wrong`

## Rule OPEN (the main claim)
For each year, learn from all earlier years only. Bet one unit, at Pinnacle's own first odds, on a side when
`final chance x odds - 1 >= 2%`, odds 1.20 to 5.00, singles, finished matches.
The official version is the hostile one: **every result is held back one extra day** before the model may know it.
Ranges are 95%, drawing whole calendar weeks again and again.

| Mark | Passes if |
|---|---|
| O1 forecasting | log loss lower than the first price's, whole range below zero, for all matches together |
| O2 money | whole range of the return above zero, all levels together, at least 100 bets |
| O3 both years | return above zero in 2025 and in 2026 separately |
| O4 not a few errors | with every match whose price later moved more than 0.4 log-odds taken out, the return is still above zero |
| O5 the close agrees | average return measured against the last fair price is above zero, whole range |

OPEN **passes** only if all five hold. Results for tour, Challenger and ITF, men and women, and 1.50 to 2.50 odds are shown but
are not extra chances to pass. If the main tour alone holds and the total does not, that is a failure with a note.

## Rule CLOSE (expected to fail; tested because it is the honest question)
Same model against Pinnacle's **last** price: log loss, and a bet when half of our disagreement gives an edge of 2% or more.
Passes only if both whole ranges are on the right side of zero.

## Rule SCORES (can our totals, handicap and set prices be believed?)
Best of three only, priced from the closing chance so that only the scoring engine is judged.

| Mark | Passes if |
|---|---|
| S1 | our own strength for each match gives the exact score a higher chance than one average per tour and surface, whole range above zero |
| S2 | for every market listed in `exam.py`, average chance said and share that happened differ by less than 2.0 points |
| S3 | for every total, handicap, first-set and 2-0 market, the slope of truth on forecast is between 0.90 and 1.10 |

A market that fails its own line of S2 or S3 is not bet live until it is mended, whatever the rest do.
Known before the exam: three-set matches are said about two points too often. Best of five is not tested and is not bet live
on anything but the winner.

## What a pass would and would not mean
- Pinnacle does not take UK customers and its first limits are small. **A pass is evidence that the forecasts know something
  early. It is not a claim that anybody can bank it.** Only live paper bets at prices that could be taken, written down before
  the match, can show that.
- "First price" is what Valuebetennis recorded as the opening price. How quickly after opening it was seen is not stated.
- No paper profit here is a proven winner until the live marks below are met.

## Live paper marks (start 29 December 2026)
Every bet is written down before the match starts, with the price, the money available at that price, the receipt of the reply it came from,
and the code version. Nothing is ever edited or deleted. Counted separately:
1. **UK-takeable** (Smarkets, after its 2% commission) - the only ones that can ever be called an edge for the owner.
2. **Everything else** (Pinnacle, Kalshi, Polymarket) - evidence about the forecasts.

Judged at 100, 250, 500 and 1,000 settled bets in each group: average return against the closing fair price first (it settles down
quickest), then profit. A group is called good only when both whole ranges, drawn by whole weeks, are above zero with at least
250 settled bets. Real money is not discussed before that, and then only with the owner's yes.
