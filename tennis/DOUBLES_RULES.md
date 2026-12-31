# Doubles at Kalshi: reason, method and marks

Written 31 December 2026, 13:39 UTC. Seen so far: the list of past markets (names, dates, contracts traded). No price has been put next to a result. The owner's yes: "yes, start on doubles". Paper only; public prices without a key; nothing here touches rule LATE.

## Why there could be something
Small doubles matches have no sharp bookmaker to copy. Kalshi names the players by surname only, few people know who they are, and the best guide (how good the four are at singles) has to be looked up match by match. We have ratings for nearly everyone.
Another project (github.com/manulbets-web/testModel) reports +16.4% on 2,030 bets on ITF doubles from July to December 2026. **So this period is not unseen by everybody:** our work can confirm or refute that claim with better ratings, but only matches still to be played can prove it.

## The matches
Kalshi's ITF men (from 8 July 2026), ITF women (8 July) and men's Challenger doubles (14 August): 10,260 matches. Main-tour doubles are left out: the other project found nothing there, and specialists' singles ratings say little.
- **Development: up to 30 September.** Everything may be tried here.
- **Exam: 1 October to 31 December.** Results are not put next to our forecasts or to prices until the model is frozen. One look.

## Traps, and what is done about them
1. **No start time is given.** A price from after the first ball already knows part of the result. So a price counts only if it stood 3 hours or more before the market closed (2 and a half hours is shown beside it). If the edge grows as the price gets later, it is suspect.
2. **Surnames only.** A player is matched by surname among those who played singles at the same event that week, then among active players of the same tour. More than one candidate: left out, not guessed.
3. **A thin market.** The bet is at the asking price with Kalshi's fee, never at the middle. Gap between buying and selling price at most 0.10. What could really have been bought is shown.
4. **Ratings as they stood the evening before**, as everywhere in this project.

## The model
Chance = f(singles strength of the four, each pair's and player's own doubles results so far), learned only on earlier months, then the leftover next to the price as in the lab.

## Marks for the exam, read once
| Mark | Holds if |
|---|---|
| **D1 it knows something the price does not** | weight of our forecast next to Kalshi's middle price above zero at 99%, one way |
| **D2 money** | bets at the asking price with the fee, at the threshold chosen in development: return above zero, whole 95% range, 400 bets or more |
| **D3 guard** | the same model with the players' ratings shuffled among matches finds nothing (z below 2) |

D1 to D3 hold: a paper rule on live doubles, with marks of its own. D1 alone: written down and watched. D1 fails: doubles are dropped at Kalshi.
Said beforehand: as far as we know a person in the UK cannot open an account at Kalshi, so even a pass is not money in the owner's hand until a firm he can use offers these matches.

## Added 13:50 UTC, before any price was put next to a result
- **Prices are far apart for most of the period.** Three hours before the close half of the ITF men's matches had 0.57 or more between buying and selling price in the first 1,231 matches fetched; 12% were within 0.10. It narrowed from November (half within 0.16) to December (0.11). The middle of 0.09 and 0.75 is not an opinion, so D1 is read only where the gap is 0.10 or less, as written above. D2 pays the asking price; the 0.10 limit stays for it too. Fewer matches than hoped will count.
- **The closing time is not proof of a start time.** Measured on 15,118 ITF singles: 21% had their listed start more than 3 hours before the close, 7% more than 4 hours. Doubles are shorter, but some prices at 3 hours will be from after the first ball. Results are therefore shown at 6 and 10 hours as well.
- **Today, 31 December, no other firm we read lists doubles** (Pinnacle, Smarkets, Polymarket: none; no main-tour doubles are on). Kalshi has 11 matches open, now with full first names and gaps of 0.01 to 0.12.
- The forecast by itself, development months, August and September, 3,377 matches: log loss 0.612 (a coin is 0.693), 66% right; ITF men 0.610, ITF women 0.573, Challenger 0.712, which is worse than a coin. With shuffled answers 0.721. How well two play together, how often they have, and the better or worse of the two add nothing.

## Frozen 14:19 UTC, before any result from October on was opened
All development prices are in: 4,741 matches, of which 468 had both sides quoted within 0.10 three hours before the close and a forecast. Weight of ours beside the price +0.12 (z 0.9); ITF women +0.72 (z 2.5), ITF men -0.16, Challenger -0.07. Mixed with the price it did not beat it (0.5447 against 0.5403) and found 18 bets.
Frozen as `work/dbl4.py` stands: one scale for both tours, all facts, own doubles skill (tau 0.6), ridge 40, half-life 240 days. Price 3 hours before the close, gap 0.10 or less, all three series together for D1; D2 bets on the mixture learned on earlier weeks, at any value above zero after the fee. ITF women alone is shown and is not an extra chance to pass.
Said beforehand: this is expected to fail.
