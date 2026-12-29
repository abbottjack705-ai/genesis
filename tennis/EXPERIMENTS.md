# Tennis experiments

Newest at the bottom. Everything tried is here, failures included. Ranges are 95%, drawing whole weeks.
"Log loss" is how far forecasts were from what happened; lower is better.

## Before 2021 data only
| Question | Answer |
|---|---|
| Which rating is best on its own? (2016-20) | Share of games won, adjusted for the opponent: 0.5544. Ordinary match-result Elo: 0.5641. The settings hardly matter near the best ones. |

## 2021 to 2024: worked out here, so nothing below is proof
| # | Tried | Result |
|---|---|---|
| 1 | Our sport model with no prices in it, against Pinnacle, 2023-24 | **Loses everywhere that matters.** Main tour 0.5887 against 0.5838 for the first price. Closest on the women's tour. |
| 2 | First price mixed with our model | Better than the first price at every level (all ranges below zero) |
| 3 | Last price mixed with our model | -0.0002 to -0.0005, not clear of zero: **the last price already knows what we know** |
| 4 | A model aimed at the games margin instead of the winner | Added nothing. Dropped. |
| 5 | Trees that learn what the first price gets wrong | Better than the plain mix |
| 6 | Trees that learn where the last price will settle | Prices went 94% to 101% of the way we said; correlation 0.40 |
| 7 | Hostile: take out every match whose price moved more than 0.4 | Main tour still +8.7%; Challenger falls to +3.6% and its edge over the close is gone. **Part of the gain is prices that were simply wrong at first.** |
| 8 | Hostile: every result held back one more day | 3,215 bets, +7.6% [+4.3, +10.8]; against the last price +1.8% [+1.3, +2.2] |
| 9 | Men and women apart | Women's main tour +13%, men's +6%, women's Challenger about +1% |
| 10 | Leak hunt | Ages and heights present for one player only hinted at the winner. Fixed: such facts count only when known for both. Results did not change. |
| 11 | Our own serve strength for each match, against one average per surface | Exact score clearly likelier. Totals, handicaps and set one honest to within about one point; three-set matches said 1 to 2 points too often, tie-breaks 1 to 2 points too seldom |
| 12 | How much form varies on the day | 0.07 men, 0.08 women, chosen on 2021-22 |

**How to read row 8.** The return (+7.6%) is four times the gain against the last price (+1.8%). The second number is measured
far more steadily. If there is a real edge at first prices, two per cent is the believable size, and the rest is luck.

## The exam: 2025 and 2026
Taken once, 29 December 2026, with the code named in `LOCKED.json`. Numbers in `results/exam_real.json`.
(A first attempt stopped while building the match table, before any forecast or score existed: `results/exam_real_attempt1.json`.
One loop was added to read counts written as text, the 2024 table was shown to be identical in every cell, and the code was locked again.)

### OPEN: passed all five marks, with a smaller edge than in development
89,914 matches, 2,762 bets, every result held back one more day.

| Mark | Result | |
|---|---|---|
| O1 forecasts beat the first price | -0.00087 [-0.00111, -0.00066] | pass |
| O2 money | **+4.8% [+1.3, +8.1]** | pass |
| O3 both years | 2025 +5.2%, 2026 +4.3% | pass |
| O4 without the big price moves | +2.6% [-1.1, +6.1] | pass as written; not clear of zero |
| O5 against the last price | **+0.7% [+0.1, +1.2]** | pass, only just |

**Read it soberly.** Against the last price, the steadier measure, the edge went from +1.8% in 2023-24 to +0.7%. Without the matches
whose price later moved a lot it is -1.2%. So the forecasts find first prices that are badly wrong; they do not have a general edge.
By level against the last price: main tour +1.5% [+0.6, +2.3], Challenger +0.6% [-0.1, +1.3], **ITF -2.7% [-3.6, -1.7]**.
At 1.50 to 2.50 the return was +1.7% [-2.3, +6.3]: nothing shown. And Pinnacle's first prices cannot be taken from the UK.

### CLOSE: failed, as expected
Worse than the last price by 0.00173 [+0.00126, +0.0022]; 5,135 bets, -0.7% [-3.7, +2.3]. **We cannot beat the closing price.**

### SCORES: S1 and S3 passed, S2 failed on three markets
Our own strength for each match makes the exact score likelier: +0.0113 a match [+0.0101, +0.0125]. Handicaps, set one, 2-0, player games and
tie-breaks were within 1.5 points. Failed: three-set matches (said 2.5 points too often), over 22.5 (2.3) and over 23.5 (2.6).

## After the exam (2025-26 now seen, so these are clues)
| Question | Answer |
|---|---|
| Why three sets too often? | One figure for how much form swings on the day was used at every level. Lower down it swings more. New figures by level, chosen on 2021-24: men .075, .08, .09 and women .08, .085, .095 (tour, Challenger, ITF). |
| Mended? | On 15,965 matches of 2025-26: three sets -0.3 points, over 22.5 0.0, over 23.5 -0.5, everything over the whole match within 1.2. **Set-one totals are 2 to 3 points off** and stay blocked. |
| Are some first prices plain data errors? | Prices that turned right round: 7 bets of 2,762. Not what drives the result. |
| Trial round of the live desk, scratch ledger | Found a fault before anything counted: average serve strengths s and 1 - s give the same scores exactly, and women's matches had been learnt on the wrong side of one half. Harmless in the exam, nonsense once averaged with the market's own figure; it had produced one false bet. Fixed (`brain.Strength`), exact scores slightly better for it (-4.41483 against -4.41566). |
| Learning in small steps (`lean.py`) against learning all at once (`brain.teach`) | Fed the same table, all 348 questions got identical facts and identical forecasts (gap 0). Building the table season by season as well, under 100 of 1,057,574 matches picked a different, equally good, archive row; final chances then moved by 0.13 points on average, 0.8 at most. Memory 0.9 GB instead of 4. `work/same.py` |
