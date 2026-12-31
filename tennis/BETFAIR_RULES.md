# Betfair Exchange: prices only

Written 31 December 2026, 14:36 UTC, before one price was read and before rule LATE had a single bet anywhere in the UK. The owner's words, asked whether to build a reader that can only look at prices and never place a bet: "yes that would be good. advance these as effectivley as you can".

## What Betfair's own pages allow (read today)
- The free **Delayed** key: "Read Only Access Allowed: Yes"; it "must also be used in simulation/practice applications where the facility to bet into live Betfair markets is not available". That is this project. For personal use only.
- The paid **Live** key may **not** be used for reading only. So this program refuses one: every reply says whether its prices are delayed, and if they are not, it signs out and forgets the key.
- Prices are snapshots **1 to 180 seconds old**.
- A sign-in lasts 24 hours in the UK and can be renewed without the password.
- Not read: the general terms on betfair.com, which turns programs away, so we stayed away. The owner should look at what they say about keeping prices when making the key. We found no rule on it in the developer pages.

## What the program can do
Five addresses and no others: sign in, renew, sign out, list the matches, read their prices. **There is no line in it that could place, change or cancel a bet**, and a test fails if one appears.
The owner signs in, in a window on their own computer (`betfair_signin.cmd`). The password is used once and never kept. The key and the pass Betfair gives back are locked with Windows' own protection for that one Windows user, outside this repository. If the computer is off for more than a day the pass runs out, the page says so, and the owner signs in again. Everything else goes on without it.

## An old price must not flatter the record
A price three minutes old, held against Pinnacle's of this second, looks best exactly when it is already gone. So a bet at Betfair takes two steps:
1. **Asked.** When LATE makes its one decision, and Betfair shows a price inside LATE's limits with 20 or more on offer, the ledger gets a line `asked`: player, price, time.
2. **Taken.** Only if a later reading, at least 181 seconds after, before the start, still shows that price or better with 20 or more on offer. That reading was taken after we asked, so the price was really there. The bet counts at the price we asked, never at a better one.

Not seen again before the start: not taken, no bet. This leaves out some bets that would have been filled at once, and it keeps the ones where the price moved our way or stood still. Both make the record worse than the truth, not better.

- **Commission: 5% of winnings**, what a customer pays who has chosen nothing. Betfair lets one choose 2% (its Basic package), once a month. It is counted at 2% only from the day the owner says they have.
- Winner of the match only, matches in the next 24 hours, singles.
- **No other rule sees Betfair.** Its prices do not enter OPEN, UK, MOVE, GAP, the fair price or the forecast. LATE's forecast, its Pinnacle bets and L1 to L3 stay exactly as they are.

## The UK record (`UK_RECORD_RULES.md`)
Still one bet a match, at the best UK price, and the choice is made at LATE's decision, without hindsight: if Betfair's asked price is worth more after commission than Smarkets' price, Betfair is the choice, **taken or not**. Not taken means no UK bet on that match, even if Smarkets had one. W1 and W2 are counted on that.

| Mark | When | Holds if |
|---|---|---|
| **B1 can it be had** | at 200 asked | shown: the share taken. Under half: Betfair's delayed prices are too old to choose by, and the UK record goes back to Smarkets first |

## Known limits
- Settled from the score by our one-set rule (a retirement counts once a set was finished). We believe Betfair does the same, but could not read its rules page.
- Matches in Australia may be charged differently; the exact rate was not found.
- A person acts on Betfair's real price, not on a delayed one. The paper record cannot show that difference.
