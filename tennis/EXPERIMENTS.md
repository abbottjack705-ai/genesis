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

## 30 December 2026: is the model good enough, and better models for the other markets
Marks written first (`MARKET_RULES.md`, `GAP_RULES.md`); finished code recorded in `results/markets_locked.txt` before 2025-26 was scored, once.

**The winner model against others, 2025-26, 87,133 matches with both Pinnacle prices** (log loss, and how often the favourite named was right)

| | All | Main tour | Challenger | ITF |
|---|---|---|---|---|
| Plain Elo | 0.5953, 67.9% | 0.6171 | 0.6038 | 0.5775 |
| Ours, no prices | 0.5783, 69.0% | 0.5943 | 0.5862 | 0.5635 |
| Pinnacle first price | 0.5671, 70.0% | 0.5898 | 0.5774 | 0.5471 |
| Ours, starting from the first price | 0.5663, 70.1% | 0.5882 | 0.5766 | 0.5465 |
| Pinnacle last price | 0.5645, 70.3% | 0.5858 | 0.5749 | 0.5450 |

**Tried on 2023-24 to better the winner model without prices** (log loss, present 0.60783): smaller steps 0.60760, men and women apart 0.60793, recent
seasons heavier 0.60802, every ITF match 0.60768, taught by past prices 0.60770, present and price-taught averaged **0.60687**. With the first
price known, that average is no better: -0.00175 against the first price, the present one -0.00181. So the ceiling is what we know, not how we learn it.

**Scored once on 2025-26**

| Market | Present | New | Gain, 95% range | Worst line off by | Verdict |
|---|---|---|---|---|---|
| First set winner | 0.60670 | 0.60641 | -0.00029 [-0.00049, -0.00008] | 0.1 points | **passes** |
| First-set games | 0.54299 | 0.54182 | -0.00116 [-0.00143, -0.00090] | 0.6 (was 3.0) | **passes** |
| Total games | 0.60411 | 0.60347 | -0.00064 [-0.00081, -0.00046] | 0.4 (was 1.4) | **passes** |
| Games handicap | 0.51199 | 0.51163 | -0.00036 [-0.00051, -0.00023] | **1.51** at -6.5 (was 1.63) | **fails** the honesty mark by 0.01; other lines within 0.9 |
| Total sets | 0.6337 (2023-24) | nothing tried was better | | 0.4 | present engine stays |
| Aces, one man | 0.38355 | 0.34398 | -0.03957 [-0.04220, -0.03675] | 0.3 | **passes** |
| Aces, one woman | 0.25975 | 0.23501 | -0.02474 [-0.02683, -0.02286] | 0.7 | **passes** |
| Aces, match, men / women | 0.36480 / 0.19470 | 0.32364 / 0.17338 | -0.04116 / -0.02132, both clear | 0.1 / 0.6 | **passes** |
| Total points | 0.58390 | 0.58398 | +0.00008 [-0.00012, +0.00031] | 1.0 | no better than the simple way, but honest: a fair price only |
| Winner, no prices | 0.57597 | 0.57526 | -0.00071 [-0.00101, -0.00039] | 1.4 | better, all of it at ITF; main tour +0.00001. Changes no bet |

**Read it soberly.** The ace gain is against a player's own average, which no bookmaker uses. The other gains are small. No past prices exist here for any
market but the winner, so none of this shows a profit. All of these start from Pinnacle's last winner price; live they start from the price of the moment.

**GAP, guard one (no result read).** Kalshi and Pinnacle are closest from two hours to ten minutes before the listed start (middle distance 0.04 log-odds,
about one point) and part once play begins, so listed starts are real and the comparison is fair. About 4% of matches offered a GAP bet.
The score waits for 150 bets.

**The handicap mended (second look at 2025-26, said so beforehand in `MARKET_RULES.md`).** Cause, found on 2022-24: the engine makes big wins by the
favourite 1.0 to 1.6 points too likely every season. Six mends tried on 2023-24 (0.53399 plain): trees alone 0.53352, worst line off by 1.64;
with lines straightened by tour on one season 0.53346, 0.30; on two seasons 0.53346, 0.45; **by tour with slope, one season 0.53342, 0.45 (chosen)**; with serve and price 0.53352
and 0.53348; everything 0.53347. On 2025-26: 0.51199 to 0.51152, **-0.00047 [-0.00061, -0.00035]**, both years, every line within **0.14** points (it was 1.51).
**Passes**, on a second look.

**Match length inside the ace model, 2023-24.** Mixing over match length and straightening each line on the season before took the worst men's line from 1.6
points to 0.2 before the one scoring on 2025-26 reported above.

## 30 December 2026: the first backtest on past odds (Polymarket, sets and games)
Marks in `BACKTEST_RULES.md`; choices locked in `work/bt_final.json` and pushed before the shut period was opened. Everything run is in `results/backtest/`.
Forecasts taught on seasons before 2026, resting on Pinnacle's *first* price. Bets at 2% to 15% value after fees. Our settling agrees with Polymarket's own on
all 14,239 lines of the open period.

| Market | Open period, to 31 August: ours minus venue / return | **Shut period, September to 20 December: ours minus venue** | **Return after fees (99% range)** | Verdict |
|---|---|---|---|---|
| First-set games | **-0.0099** / +7.0% on 259 | **-0.0272 [-0.0469, -0.0032]** on 147 lines | 11 bets: not enough | forecast better than the venue twice; money unproved |
| First set winner | -0.0034 / +2.4% on 475 | +0.0072 [-0.0033, +0.0178] | -6.0% [-24, +12] on 104 | not proved: watch |
| Total games | +0.0000 / +1.7% on 553 | -0.0023 [-0.0088, +0.0037] | -7.4% [-28, +16] on 162 | not proved: watch |
| Games handicap | 36 lines | +0.0034 [-0.0092, +0.0143] | -10.4% [-30, +4] on 228 | not proved: watch |
| Total sets | -0.0002 / -2.3% on 263 | +0.0029 [-0.0052, +0.0157] | +1.2% on 88 | not proved: watch |
| Set handicap | -0.0019 / -2.1% on 1,017 | +0.0036 [-0.0049, +0.0117] | -6.3% [-17, +7] on 407 | not proved: watch |

Also tried on the open period, none of it better than our raw chance: our chance mixed with the venue's (one mix for all, or one for each market, learnt on earlier months),
asking for 0, 2, 4, 6, 8 or 10%, and splits by age of price, level, tour, month, size and line.

**What it means.** Being a better forecast than our own engine is not being better than the market. Apart from first-set games, Polymarket's prices for these markets were as good as ours
or better, and betting them would have lost. The small profits of the open period did not come back.

**The match winner on Polymarket, 26,377 matches** (15,035 before 1 September, 11,342 after; scored once; settled like Polymarket on 15,586 of 15,592 open matches). Log loss:

| | Before 1 September | **From 1 September** |
|---|---|---|
| Polymarket, last trade before the start | 0.56185 | **0.54769** |
| Pinnacle's first price | 0.56184 | 0.55025 |
| Ours, from Pinnacle's first price | 0.56111 | 0.54962 |
| Pinnacle's last price | 0.55989 | 0.54772 |
| Ours, no prices | 0.57256 | 0.56133 |
| Ours from first minus Polymarket | -0.0007 [-0.0034, +0.0015] | **+0.0019 [+0.0001, +0.0035]: worse** |
| Our bets, 2% to 15% value | -0.1% on 4,133 | **-3.1% on 2,315, 99% range [-7.6, +2.0]** |
| GAP, G1: Pinnacle's last price against a trade under 30 minutes old | +1.3% on 716 [-3.8, +6.7] | **-1.4% on 244 [-10.1, +6.4]** |
| GAP, G2: Pinnacle's last minus Polymarket | -0.0002 | **+0.0001 [-0.0014, +0.0017]** |
| GAP, G3: Pinnacle hardly moved | +4.1% on 342 | **-10.2% on 148 [-19.8, +0.2]** |

**K, M and C all fail: on Polymarket our own view of the winner is watched, not bet. GAP: not proved.** Polymarket's last trade is as good a forecast as Pinnacle's last price, so a gap between the two says little about
which is right. By level only ITF paid in both periods, and nearly all of that where Pinnacle's price moved: probably the later price knowing more. One test of it on Kalshi is written in `GAP_RULES.md`.

## 30 December 2026: the backtest on Kalshi's past prices
**The GAP rule (`GAP_RULES.md`), 5,828 matches, scored once when 150 bets were reached.**

| Mark | Result | |
|---|---|---|
| G1 money | **-14.7% [-28.8, -0.2] on 165 bets**; won 41.2%, needed 50.4%, Pinnacle said 52.9% | clearly the wrong way |
| G2 who is right | Pinnacle 0.58199, Kalshi 0.58164: +0.0004 [-0.0015, +0.0021] | no difference |
| G3 Pinnacle hardly moved | -12.1% on 76 bets [-36.9, +16.7] | fails |

Main tour -5.6% on 102, Challenger -40.4% on 30, ITF -19.8% on 33; 2025 +17.0% on 36, 2026 -23.6% on 129. The results give both prices about the same weight (0.46 and 0.53).
**Consequence, as written beforehand: GAP is watch-only.** It is the rule behind all seven bets placed so far.

**Sets, games and our own winner view, September to 27 December, scored once** (marks in `BACKTEST_RULES.md`; every one of 8,106 open lines settles as Kalshi settled it, after a repair to 23 handicap lines and 49 unfinished scores made before the shut period was opened)

| Market | Ours minus Kalshi (below zero is good) | Return after fees (99% range) | Halves | Verdict |
|---|---|---|---|---|
| First set winner | -0.0059 [-0.0148, +0.0019] on 1,968 | -3.5% [-17.9, +12.0] on 274 | -6.9%, -0.2% | not proved: watch |
| Total games | +0.0020 [-0.0019, +0.0043] on 2,260 | -5.9% [-19.7, +10.6] on 241 | -16.6%, +4.6% | not proved: watch |
| Games handicap | -0.0017 [-0.0070, +0.0038] on 1,311 | +0.7% [-23.0, +28.1] on 203 | -16.9%, +18.1% | not proved: watch |
| Match winner, ours from Pinnacle's first price | +0.0059 [+0.0008, +0.0108] on 1,237 | -10.3% [-27.5, +3.8] on 235 | -20.7%, +0.0% | worse than the venue: watch |

Before September: handicap -0.0127 and total -0.0244 against Kalshi's middle price (both ranges below zero) with returns of -10.2% on 336 and -7.3% on 315: a middle price between a far-apart buying and selling
price is easy to beat and impossible to bet at. First set +0.0077, +6.1% on 390. Winner +0.0002, -3.8% on 807.

**What all of it says.** On past prices of two exchanges, September to December, nothing we have makes money that can be told from luck, and most of it lost. The prices of these venues are as good as Pinnacle's. First-set games is the only
market where our chance beat a venue's in both periods, on few lines and with too few bets to judge money.

**First-set games on Polymarket, both periods together (already scored; a look, not a mark).** 1,888 lines: ours minus venue -0.0112 [-0.0198, -0.0027]. Bets at 2% and more: +5.9% on 267 [-9.6, +19.3], so not told apart from luck.
The prices beaten were thin: about $5 a trade, 145 minutes old in the middle. Beating those is not beating a sharp book; the comparison with Pinnacle's own first-set prices (`duel`) is the test that matters.

**The ITF question on Kalshi: failed, dropped (30 December 2026; `results/backtest/kalshi_itf_question.txt`).** 4,940 ITF matches with a price. I2, all ITF bets: -12.4% on 159 [-28.7, +3.7]. I1, only where Pinnacle hardly moved: -6.6% on 87 [-28.5, +14.5]
(short of the 100 bets asked for, and the wrong sign). Neither mark holds, so what looked good on Polymarket (+13.6% on 202) was luck or Pinnacle being later, as the doubt written beforehand said.

**UK bookmakers' prices, first look (30 December 2026, 08:35 UTC, prices only, one moment).** Average worth of one unit against Pinnacle's fair chance, odds 1.20 to 5.00:

| | Unibet | Ladbrokes | Smarkets | Matchbook | best of the four |
|---|---|---|---|---|---|
| match winner | .929 | .911 | .893 | .896 | .933 (3 of 56 above fair) |
| total games | .936 | .931 | .885 | | .945 (3 of 76) |
| games handicap | .934 | .929 | .890 | | .938 (1 of 78) |
| set winner | .939 | .926 | .897 | | .940 (0 of 30) |
| first-set games | .906 | .905 | | | .920 (9 of 65) |
| set handicap | .925 | .914 | .853 | | .934 (1 of 50) |

So a UK bettor gives away about 6 to 8% on an ordinary line even at the best of four firms. Most of the lines above fair were on two or three big matches at Unibet, by 0.1 to 4.5%. Ladbrokes had none on 293. The exchanges look worst only because their order books are nearly empty this far out.
bet365 refuses programs; William Hill and Betfred did not answer. **Not repeated:** these firms were read before their terms were, and are switched off again (`UK_RULES.md`, last section).

## 30 December 2026: the backtest on UK bookmakers' past prices (bet365, Unibet, with Pinnacle)

Marks in `UK_BACKTEST_RULES.md`, written before any price was compared. 4,922 matches of 2026 drawn by lot, scored once. All numbers: `results/backtest/uk_bookmakers_2026.txt`.

**A. Are our set and games forecasts as good as Pinnacle's? No better, and they add nothing.** One line a match, about 3,900 each:

| Market | ours minus Pinnacle (below zero is better) | weight on ours beside Pinnacle's price |
|---|---|---|
| First set winner | +0.0001 [-0.0010, +0.0013] | +0.40 [-0.37, +1.18] |
| First-set games | +0.0000 [-0.0013, +0.0015] | +0.50 [-0.01, +0.96] |
| Games handicap | +0.0014 [+0.0002, +0.0027], worse | +0.09 [-0.23, +0.43] |
| Total games | +0.0031 [+0.0017, +0.0046], worse | -0.29 [-0.73, +0.09] |

Level with the sharp book on the first set, without having seen its first-set prices; behind it on whole-match games. So, as written: where Pinnacle quotes the line, its price is the only view.

**B. A UK firm pays more than Pinnacle says is fair (rule UK): the best lead so far, not proved.** 2,450 bets. Worth against Pinnacle's last price +4.5% [+4.2, +4.7]: holds. The same on prices the firm had set within the hour: +4.6% [+4.2, +5.0]: holds.
Money: +3.5% [-0.9, +8.4]: fails, because luck cannot be ruled out. What came back is about what Pinnacle's prices said would. Needing all three, the rule is **not** "held on past prices"; it stays on paper.
A clue, not a result, as five markets were looked at: match winner +7.7% on 996 [+2.0, +13.9]; first-set games -8.5% on 480.
Limits: the prices are what OddsPapi wrote down, and nobody has shown that each could be typed in at that minute; bet365 limits people who win.

**C. Our own view against UK prices: no market passes.** Winner -6.2% on 618, total games -9.0% on 367, first-set games -7.6% on 491, handicap +3.0% on 495, all with ranges across zero. First set winner is the one forecast better than the firm's price (-0.0023 [-0.0046, -0.0001]);
its bets are too few (147 of the 150 asked for) and turned from +32.7% to -7.5% between the halves. Aces: too few prices to say anything.

**What follows.** Bets on our own view (MODEL) are watched, not made, at Pinnacle, Smarkets and UK firms, as already at Kalshi and Polymarket; first-set games stay on paper at the exchanges. OPEN stays: it passed the exam at prices just put up, which this backtest did not touch.
The models are not the edge at these prices. If there is one, it is a bookmaker being slower than Pinnacle, and that needs (1) a second, untouched set of matches with the match winner named beforehand, and (2) a permitted source of live UK prices.

## 31 December 2026: the lab. Does a model know something the price does not?

The owner's question, and the better one: not "do we beat the price alone" but "do we add to it". Rules and marks in `LAB_RULES.md`, frozen before the exam seasons were scored; the reading behind it in `RESEARCH_2.md`; code in `lab/`. Every model starts from the price and learns only what is left over.
Gain is in log loss per 10,000 matches (price alone = 0); weight is how much of the model's correction the results ask for (0 = nothing, 1 = all of it).

| Family | July 2022 to 2024, last price: z, gain | **Exam 2025-26, last price: z, gain** | Exam, beside our present forecast: z, gain |
|---|---|---|---|
| S present sport model's facts | 9.7, +5.5 | **9.5, +4.0** | 4.2, -0.8 |
| C load: days off, recent matches, qualifiers | 8.1, +4.1 | **9.8, +4.1** | 6.4, +2.2 |
| F setting: venue, new surface, new level | 7.5, +3.1 | **12.4, +4.8** | 8.1, +2.8 |
| I network over the last 24 matches | 7.4, +3.3 | **9.3, +4.5** | inside TEAM only |
| D style: serve, return, age, fit | 4.7, +1.5 | **5.3, +1.5** | 3.6, +0.8 |
| A luck: tie-breaks, close matches | 4.1, +0.9 | **5.4, +1.7** | 5.7, +1.9 |
| B price memory | 2.6 | **4.7, +1.1** | not asked, failed before |
| E common opponents, ties | 2.2 | **0.6, 0.0: fails** | 2.7, +0.3 |
| H shape of the market | 0.2: fails, left out | not asked | not asked |
| ALL facts as one | 13.1, +9.0 | **16.2, +11.8** | 12.3, +7.1 |
| **TEAM (ALL and the network)** | 12.5, +9.4 | **15.4, +11.5 [+9.4, +13.6]** | **10.9, +6.6 [+4.7, +8.4]** |
| G height, travel, conditions (made later, development only) | 3.6, +0.7 | not asked | not asked |

**X1 and X2 hold, X3 holds at Pinnacle's last price, X3 fails for rule OPEN, X4 holds for all but E at the last price.**
Money at Pinnacle's last price where TEAM saw 2% or more: 4,410 bets, +5.3% [+1.9, +8.5]; 2025 +3.7%, 2026 +5.9%.
Rule OPEN with TEAM's forecast: 12,543 bets, +3.2% [+1.4, +5.0], but 1.1% worse than the last price; with the present forecast 3,712 bets, +5.2% [+2.5, +8.1], 0.9% better than it. OPEN keeps the present forecast.
It holds on every level and for men and women: ITF +11.0, Challenger +13.2, main tour +10.3, men +10.0, women +14.4.

**Why it was not believed at first, and what was tried against it.** A gain that grows in the exam is unusual, and a similar public project found nothing at the last price. Tried: facts held back 1, 2, 3 and 5 days (z 11.7 falls to 9.8); 16 shuffles (highest z 1.2); hidden clues found at their true size; retired matches; wrongly recorded prices; and how late the last price is (10 to 30 minutes before the start).
**Then another market** (`lab/other_market.py`, marks first): on 7,575 matches with Kalshi's price 10 minutes before the start, the correction adds to Kalshi's and Pinnacle's prices together: weight +1.80 [+1.10, +2.48], z 5.3. **Y1 holds.** So it is not a fault in one source's prices.
Money at Kalshi's real asking price and fee: 892 bets, +4.3% [-3.3, +12.3]: **Y2 fails**, not shown. From the first price: 1,834 bets, +1.7% [-3.9, +6.8]: **Y3 fails**. Pinnacle's price alone on the same matches: -11.6% on 230.

**Found and mended on the way:** a birth date in the height column of the 2026 file (20080331 cm) and heights of 0. Found by looking at the size of the corrections before any result was read. The live models read the same column; mended there too (`lean.py`), not yet on the owner's computer.

**What it does not show.** That a bettor in the UK gets these prices: that is `UK_TEAM_RULES.md`, waiting for the second UK download. That it lasts: development shrank year by year, the exam did not.

## 31 December 2026: the second UK test, and the new model at UK prices. Neither proves money

Marks in `UK_CONFIRM_RULES.md` and `UK_TEAM_RULES.md`, both written before the prices were compared. 8,000 new matches, scored once each. All numbers: `results/backtest/uk_confirm_2026.txt` and `uk_team_2026.txt`.

| Question | Bets | Return, 95% range | Answer |
|---|---|---|---|
| K1 a UK firm pays more than Pinnacle says is fair, new matches | 3,851 | +0.3% [-4.0, +4.9] | **fails** |
| K2 both tests together | 6,301 | +1.6% [-1.7, +4.9] | **fails** |
| K3 worth against Pinnacle's last price | 3,751 | +4.6% [+4.3, +4.8] | holds |
| S1 match winner alone | 1,630 | +3.0% [-2.8, +8.2] (97.5%) | **fails** |
| S2 our opening-price forecast at a UK price | 778 | +6.6% [-2.4, +14.9] (97.5%) | **fails** |
| T1 TEAM at UK prices, both sets | 3,494 | +3.2% [-0.7, +7.2] | **fails** |
| T2 only bets Pinnacle's price alone would not make | 2,341 | +2.1% [-2.3, +6.7] | **fails** |

**The soft-price rule shrank from +3.5% to +0.3% on new matches.** "Good value, money still not proved"; as written, it is not tried a third time on 2026. The clue "match winner is the good market" shrank too, from +7.7% to +3.0%.
**TEAM at UK prices is not shown either.** It said 54.2% of its bets would win, 53.7% did, 51.9% were needed. So it did about what it promised, but 3,494 bets cannot tell that from luck. Not tried again on 2026.
**Value and money do not agree.** The soft-price bets were worth +4.6% by Pinnacle's last price and brought +0.3%. Luck can do that. So can a Pinnacle price that is less fair on total games, handicaps and sets than on the winner (a guess, not tested): those markets brought -7.0%, -1.3%, -0.8% and +0.1%, the winner +3.0%.
**Not to be quoted as results:** price alone on the winner +5.0% [+0.6, +8.9] and TEAM at 5% value or more +7.2% [+1.2, +13.5]. Neither had a mark, and both contain matches of the first test.

**What follows.** Past prices of 2026 are used up for these questions. Only live paper bets, or another season's prices, can answer them.

## Doubles at Kalshi (31 December 2026)
Rules and marks in `DOUBLES_RULES.md`, written before any price was read; model frozen before October was opened; read once (`results/backtest/kalshi_doubles.txt`). Surnames matched to our singles players, singles ratings as of the day before, each player's own doubles results so far.
- **D1, it knows something the price does not: holds, narrowly.** Weight +0.24 beside the price, z 2.46 (2.33 needed), on 1,447 matches from October to December with a price gap of 0.10 or less three hours before the close.
- **D2, money: fails.** 502 bets at the asking price with the fee: +3.4% [-0.4, +7.0]. The whole range had to be above zero.
- **D3, the shuffled guard: holds,** but at z 1.6 it is not as quiet as one would like, which makes D1 look a little weaker still.
- Development had shown next to nothing (weight +0.12, z 0.9 on 468 matches), and we had said beforehand that it would fail.
- The other project's +16.4% on 2,030 bets is not confirmed here. It counted trades at the price they were made, also in markets where buying and selling prices were far apart; three hours before the close half of the ITF men's matches of the summer had more than 0.50 between them.
- By the rules this is written down and watched, no more. It is not built live: the owner is moving to UK firms, and no firm we read there had a doubles market on the day. If one does, D1 is the reason to look again.

## A wrong event name in the ledger (31 December 2026)
Smarkets writes "wta brisbane australia women singles". Our files call the United Cup's place "Australia", so 11 Brisbane qualifying matches stood in the ledger as "United Cup - Australia" whenever Smarkets was read. Found by the desk on the owner's computer. Mended the same evening: the city counts before the country, and the place more firms name before one that fewer do. A forecast is made again when its event gets a better name.
- **What it did to the numbers: next to nothing.** Same model, same prices, only the name changed: the chance of winning moved by 0.11 points at most over the 11 matches. Level, surface and round were right all along. The eight bets of rule OPEN on them stand.
- **What it could have done:** the AI is told the event's name, and would have looked for news at the wrong tournament. Its one check so far ran while Smarkets was out, under the right name.
- The old lines stay as they are. Whoever counts by event must read those 11 as Brisbane.
