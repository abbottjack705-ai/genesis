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
