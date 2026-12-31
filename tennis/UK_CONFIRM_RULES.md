# Second UK test, on matches never looked at: marks

Written 30 December 2026, 21:22 UTC, before any price of these matches was fetched. The owner's yes: "Yeah for sure" to about 18,000 matches in 22 hours, then "Speed it up a bit though 22 hours is crazy". So it is 8,000 matches, about 8 and a half hours at the provider's own speed limit
(one call every 3 seconds; one key; no way round it). At that size a true edge like the one seen (+4.5%) passes four times in five, no edge at all one time in twenty.

## Why
`UK_BACKTEST_RULES.md`, test B: when bet365 or Unibet paid more than Pinnacle said was fair, the bets were worth +4.5% against Pinnacle's last price and returned +3.5% on 2,450 bets [-0.9, +8.4]. Good value, money not proved. Only new matches can settle that.

## The matches
`past/uk_rest.npz` (`work/uk2.py`): best of three, 2026, tour, Masters, slams (women) and Challenger level, none of the 7,000 of the first draw, order fixed by a seed, one main-tour match to two Challengers. Fetched in that order until **8,000** are in; no more, whatever the count says.
If the download cannot be finished by 1 January 2027, 12:00 UTC, what is in then is scored: decided by the clock, not by results. Left out as before: not listed, not certain by both names and the day, no true start. Retired matches are not in our table.

## The questions
Everything as in test B, to the letter: the same firms, looks every 10 minutes from 24 hours to 10 minutes before the start, the same marks for value (2% on the winner, 3% on the rest, 15% at most), odds 1.20 to 5.00, two looks running, bet at the second look's price, one winner-type and one games-type bet a match, settled from the score.

| Mark | Holds if |
|---|---|
| **K1 the main question: money** | on the new matches alone, the return of all the rule's bets is above zero with 95% certainty one way (the 90% range starts above zero), at 2,000 bets or more |
| **K2 both tests together** | old and new bets together: return above zero, whole 95% range |
| **K3 value** | on the new matches: worth against Pinnacle's last price above zero, whole 95% range, and the same for prices set in the last 60 minutes |

All three: **"proved on past prices"**. The rule goes to live paper betting as soon as there is a permitted source of live UK prices, and to nothing more than paper. K1 fails and K3 holds: "good value, money still not proved"; it is not tried a third time on 2026. K1's whole 95% range below zero: dropped.

Two side questions, each with its own answer and neither able to rescue K1. As two are asked, each needs its whole 97.5% range above zero:
- **S1, match winner alone** (+7.7% on 996 in the first test, a clue found by looking at five markets).
- **S2, the rule that passed the exam, at a UK firm's price**: our winner forecast rests on Pinnacle's first price. While Pinnacle's fair chance is still within one point of its first price, bet365 or Unibet pays 2% to 15% more than our chance says is fair, odds 1.20 to 5.00, at two looks running, looks from 48 hours to 10 minutes before the start; the first such bet of a match.

Information only: each firm, each market, main tour and Challenger, more or less than 12 hours before the start, halves of the year.

## Always
Ranges draw whole weeks. Scored once; the program refuses a second look. What this cannot show: that each price could really have been taken at that minute, and how long bet365 would let a winner bet.

**Scored once on 31 December 2026 (written 06:11 UTC):** K1 fails, K2 fails, K3 holds, S1 and S2 fail: "good value, money still not proved". Not tried a third time on 2026. See EXPERIMENTS.md.
