# Backtest on UK bookmakers' past prices: marks

Written 30 December 2026, 12:50 UTC, before any past price from OddsPapi was compared with a forecast or a result. The owner said yes to the source (`PAST_PRICE_APPROVAL.json`). Known so far, from 8 matches and without reading a price:
which firms and markets exist and when their prices were set. Every number below is fixed now; nothing is tuned on these prices.

## The question
Would our models, or Pinnacle's price, have found bets that paid at prices UK bookmakers really showed? And are our set and games forecasts as good as Pinnacle's own?

## The matches
A random draw, order fixed by a seed (`work/uk0.py`): best of three, 2026, singles, every match we had a first Pinnacle price for; three main-tour matches to two Challengers and one ITF. They are fetched in that order until **3,000** are in. Then, **without results**,
the bets are counted: if any market in test C has fewer than 150, the download goes on in the same order, to 7,000 at most. Results are looked at once, after that.
Left out: matches the provider does not list or that we cannot match for certain by both names and the day; matches without a true start time (a price from play could pass for one from before it). Retired matches are not in our table of forecasts, so they are not in the draw: live, most such bets are returned.

## The prices
- Pinnacle, **bet365** and **Unibet** in one call; those two are "the UK firms" of the marks. Ladbrokes, Betway and Paddy Power afterwards, if time allows: information, marked as such.
- "The start" is the earlier of the listed and the true start. Nothing set after it is kept.
- **The moment** for tests A and C is 30 minutes before the start: the price standing then, if it had not been taken down. The firm's cut is taken out of two-way prices with `price.fair`, as everywhere here.

## Our side
Learnt from 2021-25 only. Built from Pinnacle's first winner price and then moved to Pinnacle's winner price standing at the moment (a table of seven moves, straight lines between them; matches that moved by more than .9 log-odds are left out), exactly what the live desk does. It has not seen
Pinnacle's set, games or handicap prices, nor any UK price. The winner forecast is the finished model resting on Pinnacle's first price. Aces: the scored ace model; its idea of the match's length uses Pinnacle's last winner price, which is a little later than the moment, and that is said wherever aces are shown.

## Test A: are the models as good as Pinnacle?  (first set, total games, games handicap, first-set games)
Pinnacle's most even line in each market, both sides priced. One line a match.
| Mark | Holds if |
|---|---|
| A1 better | our log loss below Pinnacle's fair price, whole 95% range |
| A2 adds something | in a regression of what happened on Pinnacle's fair chance and on how far ours is from it (log-odds), the weight on ours is above zero, whole 95% range |
A1: better than the sharp book, which nobody should expect. A2 alone: worth mixing with Pinnacle's price, by that weight. Neither: where Pinnacle quotes a line, its price replaces ours in every decision.

## Test B: the UK rule of `UK_RULES.md` on the past
A look every 10 minutes from 24 hours to 10 minutes before the start. Pinnacle's fair chance at that look; bet365 or Unibet pays 2% or more above it on the winner, 3% or more on first set, total games, handicap or first-set games at the very same line; up to 15%; odds 1.20 to 5.00; there at two looks running; bet at the second look's price.
The first winner-type and the first games-type bet of a match, the better price if both firms qualify. (Live, our own view must also not be against it; left out here, so that the rule stands alone.)
| Mark | Holds if |
|---|---|
| B1 the close | worth against Pinnacle's fair price standing at the start above zero, whole 95% range |
| B2 money | at least 150 bets, return above zero, whole 95% range |
Both: "held on past prices". B1 alone: a good sign, stays on paper. B2 with the whole range below zero, or B1 with the whole range below zero: dropped.

## Test C: our own view against UK prices
At the moment: one bet for each match and market, the one with most value at the better of the two firms. Value 4% to 15% (winner 3% to 15%), odds 1.20 to 5.00. Markets: winner, first set, total games, handicap, first-set games, one player's aces, the match's aces.
| Mark | Holds if |
|---|---|
| C1 knows more | our log loss below that of the firm's own fair price, on the most even two-sided line of each match at bet365 (Unibet where bet365 has none), whole 95% range |
| C2 money | at least 150 bets, return above zero, whole **99%** range (seven markets are tried) |
| C3 calm | return above zero in both halves of the sample, split at 1 July |
All three: "proved on past prices", still paper until live bets agree. C1 alone: the forecast is good, the price too dear. C2 without C1: luck until shown otherwise. Neither: not bet at UK firms on our own view.
Fewer than 150 bets after 7,000 matches: "not enough", never "nearly".

## Always
Ranges draw whole weeks. Shown as information and never as another chance to pass: each firm alone, each level, an 8% bar for test C, and what Pinnacle's price says our bets were worth. Settled from the score; aces from the match statistics, bets returned where there are none. Winning here would still not mean money: bet365 and the others limit people who win.
The prices stay on the owner's computer; only counts and averages come here.

## Notes added 12:54 UTC, still before any price was compared with anything
- The list of 2026 is in: 82,000 finished singles. Only one ITF match in nine has a true start, so ITF will be a small part of what is fetched; nothing is changed to make up for it.
- Bet365 shows aces as "over" only, so C1 cannot be answered for aces there; C2 and C3 can.
- Of each reply only the prices from before the start, in the markets named above, are kept, compressed, with the fingerprint of the whole reply. The download stops by itself if less than 25 GB is free.
- Which player a handicap line belongs to is checked on Pinnacle's prices in the counting step, without results: the chance to cover must grow with the line in nearly every match.
- The scoring program (`uk_score.py`) is finished and tested on made-up matches before the download. A world with nothing in it must give no bets, and one with a gift in it must find it.
- Added 13:07 UTC after a trial of 7 matches, no price read: of the 7,000 drawn, 4,922 can be found at the provider with a true start, so "7,000 at most" means 4,922 at most.
- Added 13:10 UTC: the owner said yes to the download of 3,000 matches, up to 4,922 if a market has too few bets, for Pinnacle, bet365 and Unibet. The second group of firms (Ladbrokes, Betway, Paddy Power) is not covered by that and is not fetched.
- Added 13:20 UTC, download running, no price or result seen: **a stricter mark for test B.** The provider writes a price down when *it* notices a change. In the first look bet365's winner price was in the middle 12 hours old, Pinnacle's half an hour. So a "generous" UK price may only be one the provider was slow to refresh, which nobody could have taken. Therefore **B3**: among bets at a price the firm had set in the 60 minutes before the bet, worth against Pinnacle at the start above zero, whole 95% range, on at least 60 bets. "Held on past prices" now needs B1, B2 **and** B3. For test C the same split is shown as information, and a pass in C2 whose fresh bets lose is reported as "not to be trusted".
- The download was refused once as too quick, stopped as it should, and goes on more slowly (3.8 seconds after the end of each reply).
- Added 17:08 UTC: **3,000 matches are in and counted, no result read.** Test C bets: winner 371, handicap 301, first-set games 296, total games 231, first set 100, the match's aces 37, one player's aces 9. Three markets are under 150, so by the rule above the download goes on to all 4,922. First set should then reach 150; aces will not, and will be reported as "not enough". Handicaps are read the right way round in 2,424 of 2,424 matches. Test B has 1,482 bets, 693 of them at a price set in the last hour. The scoring was rehearsed from end to end on made-up prices. Nothing else is changed.
