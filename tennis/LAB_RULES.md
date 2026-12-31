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
