# Genesis Tennis: how it runs

Paper only. It cannot log in anywhere, place a bet or move money. Written 29 December 2026.

## What to read
`paper/PAGE.md`. Bets waiting, how past bets did, how the forecasts did, matches ahead. Nothing else is needed.

## What it does by itself, every ten minutes
1. **Reads every price** at Pinnacle, Smarkets, Kalshi and Polymarket. No keys, no accounts.
2. **Works out who is playing** and where. A player or place it is not sure of gets no view of ours.
3. **Forecasts** from every match since 2009: ratings, serve and return, surface, rest, travel through an event, and how the market
   has treated each player. Then it asks where the price will settle.
4. **Prices every bet from one table**, point by point: winner, sets, exact score, totals, handicaps, each player's games, set one.
5. **Decides** by the fixed arithmetic in `LIVE_RULES.md` and writes bets into `paper/ledger.jsonl` before the match starts.
6. **Keeps the last sharp price** before the start, then settles the bet and scores the forecast.
Once a day it fetches the new results and learns again.

## What it asks of the computer
Nothing stays in memory between rounds but a waiting loop. A round takes about a minute and 350 MB; when new matches appear a helper
takes another 600 MB for some seconds. The daily learning takes about four minutes on a quiet computer, longer on a busy one: one season at a time, on half the processor, at low priority, never more than
about 900 MB, and only starts when 1.1 GB is free: otherwise yesterday's models stay and it tries again at the next round.

## Files
| | |
|---|---|
| `data.py` `ratings.py` `model.py` `level.py` `points.py` | history, ratings, winner model, serve level, scoring engine (locked for the exam) |
| `brain.py` `lean.py` | the live models; the daily learning in small steps |
| `feeds.py` `players.py` | live prices; names and competitions |
| `price.py` `decide.py` | the chance and settlement of any bet; bet or pass |
| `ledger.py` `proof.py` | the record that can only grow; the page |
| `results.py` `desk.py` `loop.py` | scores; one round; the loop that starts each round |
| `RESEARCHER.md` `paper/research/` | how matches are researched, and the notes |
| `TEST_RULES.md` `EXPERIMENTS.md` `LIVE_RULES.md` | marks set first, everything tried, how live bets are chosen |

## Running it on a Windows computer
    powershell -ExecutionPolicy Bypass -File setup_windows.ps1
does everything: its own Python folder, the match history, the learning, the tests, taking the ledger over from any other desk, one real
round, and one scheduled task, `GenesisTennis-Desk`, every ten minutes. About half an hour, and safe to run again: that is also how the
computer takes newer code (`git pull` is `python desk.py update` here). `install_task.ps1 -Remove` stops it.

**Only one computer may write the ledger.** `paper/desk_owner.json` on GitHub names it. Any other desk reads that before each round and
stops by itself. The computer sends up the ledger, the page and research notes, never code, and signs them "Genesis Tennis desk".

By hand, on any computer: `pip install -r requirements.txt`, `python first_time.py`, then `python desk.py once` or `python loop.py 24`. A computer that does not own the ledger
(`paper/desk_owner.json`) is refused, unless `GENESIS_TENNIS_LEDGER` names a copy to practise on.

## If something looks wrong
The top of the page shows the last round and any price source that failed. The page is renewed when a bet, forecast or result is written, and at least once an hour. More than two hours old: it has stopped.
`python -m pytest tests` checks the whole thing, including that no line of the ledger was ever changed.

## Whose data
Valuebetennis (CC BY 4.0), TennisMyLife, and the Jeff Sackmann archive (CC BY-NC-SA). Personal, non-commercial use. Raw files stay outside
this repository.

## Added 30 December 2026
- `mend.py` lays learnt corrections over the scoring engine for first set, total games, games handicap and first-set games, and gives fair ace odds. It only reads `models/markets.json.gz`; it learns nothing. `work/teach_markets.py` made that file here; `work/same_markets.py` shows the live answers equal the tested ones.
- The daily learning has one more step, `learn_aces`: every player's running ace rates, from results since 2021. `paper/ACES.md` lists our fair odds for the matches ahead.
- Every forecast now also holds `says` (corrected and plain chance for one line of each market) and `aces`; `paper/PAGE.md` scores the first against results.

## Rule LATE (late.py)
`lean.py` keeps one more file a season (`facts_YYYY.parquet`, from 2016) and what is known of each player (`people.parquet`). When a match comes within an hour, `lean.py late` makes the facts for the matches of the next three hours in a process of its own, from the files of just those players; the model is `late/model.json`, learned once in the cloud by `lab/late_train.py` and checked by fingerprint at every start.
Each forecast line in the ledger carries `least`: for each of the two players the lowest and highest odds worth taking, or nothing. The page shows them at the top until the start, then the UK record (`UK_RECORD_RULES.md`).
If that step fails or the files are missing, LATE stays silent for those matches and every other rule goes on. The first learning after the update reads all seasons again once.

## The AI layer (think.py, `AI_RULES.md`)
Off until `python think.py on`. Each round the desk picks up finished verdicts (ledger kind `check`, beside LATE, never part of it) and starts at most one job in a process of its own, so a slow or refused AI never holds up a round. One briefing a day after 06:00 UTC and at most six checks, 3 hours to 60 minutes before the start.
Claude first, ChatGPT when Claude's allowance is spent and in the NFL's hours. Both may only search and read web pages. Jobs, answers and reasons are in `tennis-data/live/think/<day>/` and stay there.
**Rule AI** (tandem.py, `AI_BET_RULES.md`): the last step of a check is a reader without web or tools. `tandem.page` puts the prices, Genesis's projections, our own files on both players, the research, outside views and the sceptic on one page; the reader gives a chance for every line and at most two picks. The next round seals the note (ledger kind `ai`, fingerprint only) and bets a pick at the price of the moment if it is worth it by LATE's own limits; `aisaid` opens the numbers once the match is over. From 5 January 2027, 12:00 UTC, one more job a day (`picks`) does the same for the briefing's matches, winner only. If the last reader fails, the check's verdict stands without it.

## Betfair, prices only (betfair.py, `BETFAIR_RULES.md`)
Off until the owner signs in with `betfair_signin.cmd`, on their own computer and with their own free delayed key. The password is typed there, used once and not kept; the key and the day's pass are locked by Windows in `tennis-data/live/betfair.bin`. `python betfair.py state` says `never`, `on` or `sign in again`; `signout` removes both.
While it is on, each round reads Betfair beside the other firms, but its prices go to `m['delayed']`, which only rule LATE reads. A bet there is `asked` first and becomes a `bet` only when a later reading still shows the price.
