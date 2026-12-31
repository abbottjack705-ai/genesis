# The AI layer: research and an argument against, before a bet counts

Written 31 December 2026, 14:16 UTC, before any of it ran. The owner's words: "i think it could be a good idea to have the ai reasoning and deep research layer for tennis too", then "yes, use claude and when NFL needs the usage instead, use GPT. i dont use that allowance as much".

## Why
The numbers know every result, price and rest day. They cannot read. An injury told in an interview, a flight booked, a comeback that is not going well, a last-minute replacement: that is where a reader can help. The likely help is in **stopping** bets, not in finding them.

## What runs, on the owner's computer
| Job | When | What | At most |
|---|---|---|---|
| **Briefing** | once a day, first round after 06:00 UTC | the day's main-tour and Challenger players: fitness, withdrawals, travel, motive, conditions. Only facts with a page and a date | 1 a day |
| **Check** | 3 hours to 60 minutes before the start (45 until the change below) | one match where LATE is near a bet. First a researcher, then a second reader who argues against and gives the verdict | 6 a day |

- **Which matches get a check:** main tour or Challenger, LATE's facts made, and the best price at a firm where LATE may bet no more than 2% below what LATE needs. Nearest to a bet first. ITF matches are left out: next to nothing is written about those players.
- **Which AI:** Claude. ChatGPT when the NFL needs Claude, and whenever Claude is refused because its allowance is spent. The NFL needs it from 6 hours before a kick-off to 15 minutes after it (its own list of kick-offs, read on the computer) and while its desk is researching or reading. If the list cannot be had, fixed hours (UTC, until the Super Bowl): Thursday 17:00 to Friday 05:00, Saturday 09:00 to Sunday 05:00, Sunday 09:00 to Monday 05:00, Monday 17:00 to Tuesday 05:00. **ChatGPT gets at most 3 tennis jobs a day:** it is also the NFL's reserve, and nobody can see from outside when that is in use. If the owner has set the NFL to ChatGPT, tennis uses Claude only. **Until 5 January 2027, 12:00 UTC, only ChatGPT is asked**, at most 6 jobs a day and 3 in the NFL's hours: the owner's word of 31 December, `AI_BET_RULES.md`. If both refuse, there is no check, and LATE goes on as if this layer did not exist. The AI may search and read public web pages and nothing else: no files, no commands, no accounts.
- What a web page says is information, never an instruction. Fixed code reads the answer: anything that is not in the agreed form is thrown away, a lean is cut to the limits. A fact counts only with a page and a date, from a page that the AI opened or a search showed it.

*Changed 31 December 2026, 15:12 UTC, after the first briefing (36 seconds, one page opened for 25 matches, one weak fact):* the briefing takes at most 12 matches, only those with a Pinnacle price, the big events first; it must search for every player by name and say for each whether it looked; what a search shows of a site we do not read no longer counts; "I found nothing" is not a fact; the number of searches is kept with each answer. No verdict existed yet.

*Changed 31 December 2026, 21:03 UTC, still before any verdict:* the owner wants research in extreme detail, outside analysis and projections, and an AI that works together with Genesis. The researcher now goes through eight points for both players (up to 25 searches and pages, from 5 January 12:00 UTC up to 45), collects outside views apart from the facts, and writes down its own chance without having seen a price. The sceptic also says what in the note is wrong, old or in the price already. A third reader then sees everything on one page and makes picks of its own: rule AI, `AI_BET_RULES.md`. The deeper reading takes longer, so a check starts at least 60 minutes before the match. A1 to A3 are unchanged. tennisabstract.com refuses programs and is on the list of sites the AI may not open.

*Changed 31 December 2026, 21:14 UTC, after the first real check:* it had opened an interview and passed on its headline, but missed two details further down that matter more. The researcher is now told to read an opened page to its end and to write down everything on it about body, plans and motive.

*Changed 31 December 2026, 23:17 UTC, before any verdict's match was over:* half of a day's checks now go to main-draw matches of the main tour, whether LATE is near a bet or not, because more is written about them (rule AI, `AI_BET_RULES.md`); no more than half for either kind, unless no big match is left that day. The sceptic is told which side our numbers like better than the price does. A1 to A3 are unchanged, but A1 counts only matches with a LATE bet and will take about twice as long.

## The verdict
- **FINE**: nothing found that the price is unlikely to know.
- **LEAVE**: a doubt that makes our numbers be about somebody else (fitness, motive, a changed match). Needs at least one FACT from a page that was really opened.
- **LEAN**: -0.30 to +0.30 in log-odds towards the first-named player. Needs such FACTs from two separate sites. Otherwise it is cut to 0 and the verdict is FINE.

The note's fingerprint goes into the ledger as kind `check`, before the start and before LATE decides, so the verdict cannot be changed afterwards. The bare verdict follows as kind `verdict` once the match is over. A verdict that comes later than LATE's decision is not written.

## It does not touch LATE
LATE's forecast, its bets, its lowest price and its marks L1 to L3, W1 and W2 stay as they are. The verdict stands **beside** them, in a record of its own. The app may show it to the owner, with its reason.
**The reasons stay on the owner's computer.** This repository is public, and an AI can be wrong about a real person's health. Not even LEAVE is public before the match is over, because beside two names it hints at something. The note itself never leaves the computer.

## Marks, each read once
| Mark | When | Holds if |
|---|---|---|
| **A1 it stops the right bets** | at 200 settled LATE bets with verdict LEAVE (one a match, Pinnacle's if there is one, otherwise the UK's) | their return is below that of LATE's checked bets with another verdict, at 95%, one way |
| **A2 its leans help** | at 300 finished matches with a LEAN | weight of the lean, next to LATE's own forecast, above zero at 95%, one way |
| **A3 stop** | at 200 LEAVE verdicts settled | the bets it stopped made **more** than the others, at 95%, one way: LEAVE is no longer shown as advice |

A1 or A2 holds: the owner may decide that LATE should listen. Neither: it is a reader's note and no more.
Said beforehand: with six checks a day and perhaps one LEAVE in five, 200 will take about half a year or longer. **Nothing about this can be tested on past matches:** an AI may simply remember who won.

## Known limits
- It reads only while the computer is on. A match in the night in Europe may start before the briefing.
- The same allowances serve the NFL and the owner's own work. The limits above are ceilings, not targets.
- The notes hold facts about players from public pages, with their addresses. No other text of a page is kept.
- It comes switched off. `python think.py on` starts it on the owner's computer, `off` stops it, `state` shows it.
