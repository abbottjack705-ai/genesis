# The lab: does a model know anything the price does not?

Written 31 December 2026, 01:38 UTC, before any family below was built or scored. The owner's aim: models "tested to see if they add anything to the market. That way we know we have something that isn't there, then we can investigate and find the angles to develop. Models can be in families".

## The question, and why it is asked this way
A model that forecasts well alone can still be worth nothing: Benter (1994) shows two horse models equally good alone (.1016 and .1014), of which one adds .0090 to the public's odds and the other .0002. A model that disagrees with the price is not evidence either: a badly
scaled model also disagrees with a correct price (Yushkov 2026, 5,498 tennis markets). So every family here **starts from the price** and learns only what the results say the price got wrong. The price already carries everything the family knows in common with it.

Two prices are the start:
- **K, Pinnacle's last price.** The hardest test there is: anything that adds here is knowledge nobody has put in the price.
- **O, our own present forecast from Pinnacle's first price** (rule OPEN, which passed the exam). Anything that adds here makes the one rule we bet better.

## The families (reason first)
| | Family | Why the price might miss it |
|---|---|---|
| A | **Luck**: tie-breaks, deciding sets and break points won beyond what the points say; winning with fewer points | Bettors see who won, not how. Luck fades, reputation does not. |
| B | **Price memory**: how a player has done against his own prices, by surface, level, favourite or outsider | Some players are followed or forgotten for long. |
| C | **Load**: games and matches in the last days, long matches, days off, weeks on the road, move of surface | Public, but tedious to add up at the lower levels. |
| D | **Style**: aces, double faults, first and second serve, return, hand, height, and how the two fit together | A rating is one number; two styles meet. |
| E | **Common opponents and ties**: who beat whom by how much, and players who do well against this kind of opponent | A price follows one ladder; tennis is not always a ladder. |
| F | **Setting**: this player at this place before, first match on a surface, level steps up or down, matches after a title or a long run | Motives and habits that a rating does not hold. |
| G | **Conditions**: height above sea, speed of the courts, indoor, against each player's serve | Slow to be noticed at small events. |
| H | **Shape of the market**: the bookmaker's cut, how far and which way the price moved, distance from the strength the older prices gave | Overreaction, or not enough of it. |
| I | **Learned from the sequence**: a neural network that reads both players' last matches one by one, starting from the price | What we did not think of. |
| S | **Present sport model**, for comparison | It is what we have. |

## The test
1. Matches of 2022 to 2024 with both prices (corrected 01:41 UTC, before any family was scored: there are no prices for 2021). A family learns on everything before a half-year and is scored on that half-year: from July 2022 for K, from January 2023 for O. Every fact is from earlier calendar days.
2. Each family makes one correction to the price: the average of a straight-line and a tree model, settings the same for all, fixed before the first run. No choosing.
3. **Score: the correction's weight when put next to the price** (0: knows nothing the price does not; 1: exactly right in size), with its range drawn from whole weeks. And the gain in log loss with the weight learned on earlier matches only.
4. **Two checks on the test itself**, before any family is read: the same families with the players' facts dealt out to the wrong matches must show nothing; the price secretly pushed 2% towards the true result must be found.
5. Many families are asked, so chance hits are expected. A family goes on only if it holds with the false-discovery rate at 10% over all families and both prices.
6. What goes on is scored **once** on 2025 and 2026, with everything frozen: weight above zero at 97.5% one way, and a gain in log loss whose whole 95% range is on the right side, with a Holm correction for the number that went on. Those two seasons have been used before for other questions; that is said with the result.
7. Only then money. And only then a rule on paper, with its own marks.
8. Every family is written down in `EXPERIMENTS.md`, whatever comes out.

"Where does it work" (level, tour, surface, price range) is read only for a family that passed 5, as a clue for the next family, never as a result.

## What goes on to the exam (written 31 December 2026, 02:04 UTC, before any 2025 or 2026 score)
Development, July 2022 to 2024: 17 questions asked so far (the families at K and O). Held at a false-discovery rate of 10%: at K S, C, F, I, D, A, B, E; at O C, F, S, A, E, D. Did not hold: H at K, H and B at O. The two checks on the test itself were passed first (hidden clues worth 1 and 2 points
found at 4.2 and 9.6 standard errors; 16 shuffles: mean +0.1, spread 0.8). Hostile tests passed: every fact held back 1, 2 and 5 more days (11.3, 10.6 and 9.8 standard errors against 11.7); matches whose price hardly moved; small cuts. The gain fell from year to year (12.7, 9.4, 6.8 per 10,000).

**The candidate, frozen: TEAM** = weight 1 x the correction of all facts together (ALL: families A to F and S, `bench.py`) + weight 2 x the network's (I, `sequence.py`, two seeds). The weights are learned on earlier matches only (`team.py`). Every half-year of 2025 and 2026 is forecast by models that saw only what came before it.

| Mark | Holds if |
|---|---|
| **X1** TEAM adds to Pinnacle's **last** price | weight above zero and gain in log loss above zero, both at 98.75% one way (two main questions, so half of 2.5% each; if one holds, the other is read at 97.5%) |
| **X2** TEAM adds to **our own present forecast** from Pinnacle's first price | the same |
| **X3** money, only read if X1 or X2 holds | X1: bets at Pinnacle's last price where TEAM sees 2% or more, odds 1.20 to 5.00: return above zero, whole 95% range. X2: bets at Pinnacle's first price by rule OPEN with TEAM's forecast: return above zero, whole 95% range, **and** not worse against the last price than the present forecast on the same matches |
| **X4** every family alone | weight above zero, Holm over all of them. Says which families stay on the team; saves nothing if X1 and X2 fail |

Said beforehand: the present forecast has been scored on these two seasons before, the new families have not. Our data source's "closing" price is taken as it is; how late it really is, is being measured on the owner's computer without results, and if it turns out to be early, X1 is reported as "adds to an early price", whatever its size.
If X2 holds: TEAM replaces the forecast in rule OPEN on paper. If X1 holds with X3: a paper rule at the price of the moment, with marks of its own. Whatever fails is written down and not asked again of these seasons.

**How late the "closing" price is (31 December 2026, 02:15 UTC, before the exam was scored; no result read).** Against Pinnacle's own history on 4,254 matches of the first UK test: the middle distance is smallest 10 to 30 minutes before the start (0.001 in log-odds), 0.0035 at the very last price, 0.007 an hour before, 0.033 four hours before. 95% of our pairs were on show at
Pinnacle, in half of the matches still at the start. So it is a real last price in the seasons of the exam. Two limits: three in ten matches are more than 0.02 from the very last price, most on the main tour; and it says nothing about 2022 to 2024.

**A fault in the facts, found and mended before the exam was scored (31 December 2026, 02:25 UTC).** Checking only the size of the corrections showed three far too large. Cause: in the 2026 tour file one player's birth date stands in the height column (20080331 cm); other rows have a height of 0. Heights outside 140 to 230 cm now count as unknown.
D, S and ALL were made again for 2025-26; nothing else was touched and no result had been read. `places.py` also differs from the locked list: it only looks up towns for family G, which is not in the exam.

## The exam, scored once on 31 December 2026, 02:30 UTC (86,232 matches of 2025 and 2026; `results/lab_exam.json`)
- **X1 holds.** TEAM next to Pinnacle's last price: weight +1.48 [+1.30, +1.68], z 15.4; gain in log loss +11.5 per 10,000 [+9.4, +13.6], lower end at 98.75% +9.5.
- **X2 holds.** TEAM next to our present forecast from the first price: weight +1.82 [+1.50, +2.16], z 10.9; gain +6.6 [+4.7, +8.4], lower end +4.4.
- **X3 holds at the last price**: 4,410 bets, return +5.3% [+1.9, +8.5]; 2025 +3.7%, 2026 +5.9%. **X3 fails for rule OPEN**: 12,543 bets return +3.2% [+1.4, +5.0], but they are worth -1.1% against the last price where the present forecast's 3,712 bets are worth +0.9% (and returned +5.2%). So rule OPEN keeps its present forecast.
- **X4**: at the last price S, C, F, I, D, A and B add something after Holm; E does not (p 0.27). Next to our present forecast C, F, S, A, E and D do.
- The gain is larger than in development, not smaller. That is unusual, so it is checked against other sellers' prices before anything is built on it.

## Check on another market (marks written 02:32 UTC, before any result of it was read)
Kalshi's own buying and selling prices 10 minutes before the listed start (`work/gap3.py`: 40,086 matches drawn from June 2025 to December 2026), joined to TEAM's correction from the exam. If TEAM only repairs faults in our source's Pinnacle prices, it will add nothing here.
- **Y1** the result explained by Kalshi's middle price, Pinnacle's last price and TEAM's correction together: weight of the correction above zero, 97.5% one way.
- **Y2** money at the price a buyer really pays (asking price plus Kalshi's fee of 0.07 x p x (1-p)): bets where TEAM sees 2% to 15%, odds 1.20 to 5.00, gap between buying and selling price at most 0.05. Return above zero, whole 95% range. Shown beside it, with no mark: the same rule with Pinnacle's price alone (the dropped rule GAP).
- **Y3** the same money question with TEAM's forecast from Pinnacle's **first** price, which is known many hours earlier: no reading of a late price at all.
Said beforehand: these matches are inside the exam's two seasons, so this is a check on the prices, not a second proof on new matches.
