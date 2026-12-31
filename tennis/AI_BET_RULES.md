# Rule AI: the AI's own picks, made with Genesis's numbers in front of it

Written 31 December 2026, 20:55 UTC, before any code of it ran and before any pick. The owner's words: "could we not run a separate AI betting one?", then "yes but i think the AI should work in tandem with genesis and should consider, as NFL does, external analysis and projections, its own extreme detail level research and reasoning, and genesis projections to make its choices". Paper only.

**Why it might work.** Genesis knows every score, serve figure, rest day and price, and cannot read. A reader can: how a match was lost, what a player said, a coach gone, a slow court. Neither sees the whole. One mind that has both on one page may weigh them better than either alone.
**Why it might not.** Pinnacle's price already holds most of what is written. An AI can be moved by a good story, and its own forecasts have no past to be tested on.

## What it sees, all on one page
1. **The prices**: Pinnacle's first and present one, the other firms'.
2. **Genesis's projections**: ratings alone, the forecast, rule LATE's forecast where it is made, sets, games, serve strength, aces.
3. **The two players**: figures from our own files, their last ten matches, their meetings.
4. **Its own research**: a researcher reads the web about both players, their last matches, health, travel, motive, conditions and how the two styles meet. The researcher is not shown a price or a number of ours, and first writes down its own chance (*the blind chance*).
5. **Outside analysis and projections**: what previews, analysts and rating sites say about this match, with their chance if they give one and their best reason.
6. **The argument against**: a second reader attacks the note and the bet our numbers like.

Then a third reader, with this page and no web, no files, no tools, gives **a chance for every line on the page**, says what moved it away from Genesis, and picks **at most two** bets, or none.

## Which matches
| From | What |
|---|---|
| now | the six daily checks of `AI_RULES.md`, one short question more for each |
| 5 January 2027, 12:00 UTC, when the owner's allowance starts afresh | the research goes deeper (up to 45 searches and pages, before that 25), and the matches of the morning briefing, at most 12, are judged too: match winner only, one short question a day |

Which AI is asked, the NFL first, at most 3 ChatGPT jobs a day: as in `AI_RULES.md`, except as changed below.

*Changed 31 December 2026, 21:10 UTC, before the first pick:* the owner's words: "use chatgpt for tennis until the 5th if youre worried about claude usage". Until 5 January 2027, 12:00 UTC, only ChatGPT is asked, for the briefing too, and Claude's week is left to the NFL. ChatGPT gets at most 6 tennis jobs a day in that time (the owner at 21:16 UTC: "yeah for sure, 6 even as tennis is higher volume"), and still 3 in the NFL's hours, because it is the NFL's reserve. So there are at most the briefing and 5 checks a day until then.

*Changed 31 December 2026, 22:46 UTC, after the first check with a pick and before the first bet of this rule:*
- **Never above 3.00**, the price as the firm shows it, also at Pinnacle. The owner's answer to that question at 22:45 UTC: "yes". It is for this rule only; LATE and the others keep the limits they were tested with.
- **The AI is shown only prices it can have**: within the limits, with at least 20 on offer. Its first pick was a price of 3.45 with 0.80 behind it, so no bet could follow.
- **A pick needs more than arithmetic.** That first pick had Genesis's chance to the decimal and no other reason, while its own research leant the other way. The question now asks for something that speaks for the pick besides Genesis's number. The code does not enforce it: it counts apart the bets where the AI's chance is a point or more from Genesis's and those where it only agreed.

*Note, 31 December 2026:* these three changes were written at 22:46 UTC and ran on the owner's computer from 22:50:41. The first bet of this rule was made at 22:49:14, so still with the old questions (Olivia Gadecki to win, Smarkets 1.42, ledger line 1118). It is within the new limits, stands, and counts like any other: among the bets where the AI only agreed with Genesis.

## From a pick to a paper bet, by fixed code
- The AI names the line and its chance. The code bets **one unit** at the best price of the moment at a firm open to the UK, and one at Pinnacle as the yardstick, if that price is worth 2% to 15% by the AI's chance after fees, odds 1.20 to 3.00, enough money on offer. All but the 3.00 are LATE's own limits. The strength the AI gives (1 to 3) is written down and changes no stake: at the NFL feeling surer did not win more often.
- Only in the 40 minutes after the answer, and not in the last 3 before the start. No price worth it by then: no bet.
- In one match at most one bet on who wins, in any form, and one on how long it lasts. A match judged in the morning and again in a check: the bets already made stand.
- No Betfair: its prices come late, and only rule LATE has the second look that makes up for it.
- The note is sealed in the ledger as kind `ai` (its fingerprint only) before the start. Its chances are written as kind `aisaid` once the match is over. The reasons never leave the owner's computer: see `AI_RULES.md`.

It is a record of its own. LATE, its marks, and the verdicts of `AI_RULES.md` are untouched, and no other rule loses a bet to it.

## Marks, each read once
One forecast a match counts: the check's if there is one, otherwise the morning's.
| Mark | When | Holds if |
|---|---|---|
| **P1 it knows something the price does not** | 1,000 finished matches | weight of its move away from Pinnacle's price of that moment, beside that price, above zero at 99%, one way, and a gain in log loss |
| **P2 it adds to Genesis** | the same 1,000 | the same for its move away from Genesis's forecast, beside that forecast |
| **P3 money** | 1,000 settled bets at firms open to the UK | return above zero, whole 95% range |
| **P4 stop** | 300 such bets, and every 300 after | whole 95% range below zero: its bets are only watched from then on |

P1 without P2: it only copies Genesis, and is not worth its allowance. P2 holds: the owner may decide that LATE should listen to it, or that the two become one list.
Said beforehand: a typical move is small, so 1,000 matches will show only a clear skill (about z 2 if its moves are right in full). Six a day is half a year, with the morning's about two months.

**Shown beside it, no marks:** LATE's bets in the same matches (a kind week flatters both); bets where LATE and the AI are on the same side; bets on its own chance and bets where it only agreed with Genesis; the blind chance against the price; how often it takes the favourite; Claude and ChatGPT apart.

## Known limits
- It cannot be tested on past matches: an AI may remember who won.
- One answer is partly chance: asked twice it may pick differently.
- Previews mostly repeat the price. Their number is information, not a vote.
- It costs allowance. `python think.py off` stops it together with the rest of the AI layer.
