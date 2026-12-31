# Rule LATE: the lab's model on live paper

Written 31 December 2026, 10:28 UTC, before any code of it ran and before any live price was put next to it. The owner's yes: "yes, build it and put it on the PC". Paper only.

**Why.** `LAB_RULES.md`: X1 and X3 held, and said that a paper rule at the price of the moment follows, with marks of its own. Every past price of 2025 and 2026 has been looked at. Only matches not yet played can say more.

## The model
Families A, B, C, D, F and S together, called LIVE. Left out: E, which failed the exam, and the network I, which added nothing measurable to the rest. Development, last price: LIVE z 13.2, gain +8.95; ALL z 13.1, gain +9.0; TEAM z 12.5, gain +9.4.
It is LIVE, not TEAM, that runs. TEAM passed the exam; LIVE is part of it and was not a question of the exam. Its exam numbers may be read as information only.
Learned once in the cloud on all priced matches from 2021 to December 2026, stored as a file with its fingerprint, and **not learned again before the marks below are read**. The facts themselves are renewed every day from the PC's own season files.

## The rule
One decision a match, at the first look with 30 to 3 minutes left before Pinnacle's listed start, singles, both players known, both of Pinnacle's prices on show:
1. The forecast: Pinnacle's fair chance of that moment, moved by LIVE's correction. Written into the ledger for **every** such match, bet or no bet.
2. A bet of one unit where a price is worth 2% to 15% by that forecast, odds 1.20 to 5.00, enough money on offer as for the other rules. The best one in each group of sellers. Pinnacle, Smarkets and Matchbook: paper bets. Kalshi and Polymarket: watched without a stake, because Y2 and Y3 were not shown.
3. The other rules are not touched, and LATE neither takes their place in a match nor loses its own to them: it is counted apart.

## Marks, each read once
| Mark | When | Holds if |
|---|---|---|
| **L1 it knows something the price does not** | at 4,000 matches with a forecast and a result | weight of the correction next to Pinnacle's price of the moment above zero at 99%, one way, and gain in log loss above zero |
| **L2 money at Pinnacle's price** | at 2,000 paper bets there | return above zero, whole 95% range |
| **L3 stop** | at 500 bets and at every 500 after | whole 95% range below zero: the rule stops |

At the exam's size of effect L1 would stand at about z 3.3 at 4,000 matches. L2 at +5% would clear its mark about half the time at 2,000 bets, which is roughly a year.
L1 fails: the model does not work on new matches; it is taken off. L1 holds and L2 fails: it knows something, but not enough to pay Pinnacle's cut; it stays as a forecast. Both hold: only then is it worth talking about real money, and that is the owner's decision alone.

## Known limits, said beforehand
- The desk only looks while the owner's computer is on and signed in, so it sees some matches and not others. That does not depend on results.
- The day's facts are only as fresh as the results file. Held back 5 days in development the effect kept most of its strength (z 11.7 to 9.8). How many days old they were is written with every forecast.
- A UK bettor cannot use Pinnacle. L2 is a test of the model, not of the owner's wallet.

**Changed 10:31 UTC the same day, still before any live price.** The facts are now computed only from what the PC can know before a match (`lab/live.py`): the last rank seen, each player's own hand, height and birth date, no entry type, no hour, and without two style facts that need every opponent's own history. Learning and live use run the same code. Development: z 13.6, gain +9.3 [+6.4, +12.2], against z 13.2, gain +8.95 with the match's own file row. So nothing in the lab's result came from facts that were only known afterwards.

**Built and checked by 10:43 UTC on 31 December 2026, before the first live decision.** Model `late/model.json`, 180,482 matches, fingerprint 27980b01b58f. The facts the PC makes were compared with the lab's on four real days of 2025 and 2026: corrections correlate at 0.999996 (`work/same_late.py`).
Information, not a mark: walk-forward on the exam seasons, which had been read already: z 16.2, gain +11.8 [+9.6, +14.1]; at Pinnacle's last price 8,145 bets, +5.2% [+3.2, +7.3] (2025 +6.2%, 2026 +4.5%).
L1, L2 and L3 are worked out by `late.py` from the ledger alone and shown on the paper page; L3 stops the bets by itself.

**Added 14:06 UTC the same day, before any LATE bet.** The bets at UK firms are also counted alone, with marks W1 and W2: `UK_RECORD_RULES.md`. L1 to L3 are untouched. When L3 stops the rule, the UK bets stop too; W2 stops only the UK's.

*31 December 2026, 14:57 UTC, before any LATE bet existed:* the facts of a match are made again when its first price changes, which happens when Pinnacle joins after another firm. Until now they would have kept the other firm's first price if they had been made already. With the AI reader on they are also made up to 3 hours before the start instead of 1. Model, moment, limits and marks are the same.
