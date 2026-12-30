# UK bookmakers: what is claimed, and what would prove it

Written 30 December 2026, 08:33 UTC, before any UK bookmaker's price was compared with Pinnacle's. (Seen beforehand, while finding out how the replies are written: the prices of one match, Alcaraz v Zverev, at
Ladbrokes, Unibet and Matchbook. They were not set against Pinnacle's.)

## The sources
Public replies that need no account or key and answered a program that says it is one. One look each round (about every ten minutes); if one refuses, it is left alone.

| Source | What it is | Cut |
|---|---|---|
| **Unibet UK** | bookmaker (its prices are made by Kambi, which supplies other UK brands too) | in the price |
| **Ladbrokes** | bookmaker. Coral showed the same price on 539 of 539 lines matched, so Coral is not asked | in the price |
| **Matchbook** | UK exchange, often empty | 2% of winnings, from review pages, not from Matchbook itself |

bet365 refuses programs and is left alone. William Hill and Betfred did not answer.

## The claim: rule UK
A UK bookmaker pays more than Pinnacle's fair chance says it should.

**Why it could be true.** A bookmaker is not a market. It sets its own prices for customers who mostly bet for fun, covers hundreds of small matches with few people watching, and can be slow when Pinnacle moves. The rule that failed
on Kalshi (GAP) was tried against an exchange, where traders correct a wrong price themselves; that result says nothing certain about bookmakers.
**Why it may be false.** The same arithmetic did fail on Kalshi. UK firms take a cut of roughly 5 to 7%, so a price must be a long way out before it pays. Both also buy or copy sharp prices.
**Why it may be true and still be no use.** UK bookmakers limit or close accounts that win. A pass here would be a small, short-lived edge.

## The bet
- Unibet or Ladbrokes pays 2% or more above Pinnacle's fair chance on the match winner, or 3% on any other line Pinnacle quotes exactly. Never from our own table alone.
- **Seen twice.** The value must be there at two looks running, on the same line at the same firm, at least 4 minutes apart. The bet is written at the second look's price. A person types bets in by hand: a price that lasts seconds does not count.
- Our own view must not be against it (levels where we have a view). Everything else as in `LIVE_RULES.md`: odds 1.20 to 5.00, above 15% is treated as a mistake, best of five winner only, singles, one unit.
- One winner-type and one games-type bet for each match across all UK firms together: the best one. They share the group `uk` with Smarkets.
- The most they would accept is not shown, so nothing is known about size.
- Matchbook is an exchange: a price there better than Pinnacle's is GAP, which is only watched.
- Our own view (MODEL) and OPEN may be bet at all three, as at Smarkets: no past prices exist to test them on. Counted apart.
- Settled from the score, as at Pinnacle: a winner bet stands after one full set (what a comparison page says for Ladbrokes, Coral and Unibet); everything unfinished is returned.

## Marks
| Mark | Holds if |
|---|---|
| U1 the close | at 250 bets or more with a true closing price: the average worth against Pinnacle's fair closing chance is above zero, whole 95% range |
| U2 money | at 250 settled bets or more: the return is above zero, whole 95% range |

Both: "worth talking about", no more. U1 or U2 with the whole range below zero at 100 or more: moved to the watch list. Looked at when 100, 250, 500 and 1,000 have settled, as in `TEST_RULES.md`. Unibet and Ladbrokes, and the levels, are shown apart; they are not extra chances to pass.

## Also kept
Every reply is saved unchanged on the owner's computer from the first round on. In a few months that is a past record of UK prices, which nobody gives away, and the models can then be tested against it.

## Stopped, 30 December 2026, 08:44 UTC: the terms came second and should have come first
None of the three is read any more. What their published terms say:

| Firm | Terms | How it is known | Now |
|---|---|---|---|
| Ladbrokes | General Terms clause 15 lists site scraping, by bots or other software, among what is forbidden; 19.2 bars publishing its content | read by another session; the page refused this one | reader removed |
| Unibet UK | General Terms 19.6: odds are for personal use, passing them on is forbidden; nothing found that names scraping. Its price host refused the request for robots.txt | the same | switched off, owner decides |
| Matchbook | robots.txt bars only `/reports/`. Fair Usage Policy 3.5(c): no redistributing without written consent. Its guide describes logging in; whether reading without an account is meant to be allowed is not said | read here too | switched off, owner decides |

This repository is public and the ledger goes into it, so a bet at any of them would have published its price. If one is ever switched on, its prices must stay out of here.
The averages in `EXPERIMENTS.md` were made before the stop. No single price from these firms is in this repository.

## A source that may do instead: OddsPapi (terms read 30 December 2026, nothing downloaded; needs the owner's yes)
- Free plan: 250 requests a month. Past prices since January 2026 "are free and never use your request quota", finished matches only, up to three bookmakers a call, at least 3 seconds between calls. Each price change comes with its time. Its guide names backtests as a use.
- Terms, section 3: no reselling, repackaging or redistributing the data as a product. Section 4: the key is personal. Nothing said about storing. So: replies stay on the owner's computer, only our own results go in here.
- Lists 133 bookmakers for tennis, bet365 among them; Ladbrokes, Unibet and William Hill were not in the part of the list shown. Markets listed: winner, total sets, set handicap, exact score. Total games, games handicap and first-set games were not listed. To be checked with a few calls before anything is planned on it.

## What the past says (30 December 2026, `EXPERIMENTS.md`)
On 4,922 past matches at bet365 and Unibet the rule's bets were worth +4.5% against Pinnacle's last price [+4.2, +4.7], also on fresh prices (+4.6%), and returned +3.5% on 2,450 bets [-0.9, +8.4]. Not proved: luck is not ruled out. It stays switched off live until there is a permitted source of live UK prices, and on paper after that.

**What OddsPapi's free plan allows (documents read 30 December 2026).** Past prices of finished matches are not counted against the 250 requests a month; prices of matches not yet played are (one bookmaker, up to five tournaments a request). So checking the rule on more past matches costs nothing,
while running it live would be about eight requests a day, shared with Darts: a small check, not a desk. Neither is approved yet.
