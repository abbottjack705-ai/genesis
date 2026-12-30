# Better models for the other markets: marks

Written 30 December 2026 before any of these models was built. The owner asked for first set, handicaps, match winner, total points, total sets,
total games and ace milestones.

**Learning and proof.** Ideas are chosen on 2023 and 2024 only, always learning from earlier years. Then each finished model is scored **once** on
2025 and 2026, learning only from the years before each. (Those years were opened by the exam of 29 December, for the winner and as a check of
the scoring engine. These new models have never been scored on them.) Ranges are 95%, drawing whole weeks.

## Why each should work
| Market | Today | The idea |
|---|---|---|
| First set, total sets, games handicap, total games, first-set games | one scoring engine: the winner's price and one serve strength decide everything | Real matches differ from the engine's perfect-coin assumptions in ways that repeat: tired players, lopsided matches that are over early, breaks that come in runs, players who start slowly. Small trees learn **only the correction** to the engine, so with nothing to learn they change nothing |
| Match winner | trees on results | averaging in a second set of trees taught by past closing prices, a less noisy teacher than single results |
| Total points | nothing | how many games there will be (the engine) times points a game, which depends on how strong serving is and on both players' habit of long games |
| Aces | nothing | a player's own ace rate, the opponent's habit of giving them up, surface and event speed, times how many service points there will be |

## Marks
| Mark | Holds if |
|---|---|
| **B better** | log loss on 2025-26 below the present model's, whole range below zero. Present model: the live engine; for total points, the engine's games times one average for tour and surface; for aces, the player's own average over the last 52 weeks with the tour's share mixed in |
| **H honest** | for every line, the average chance said and the share that happened differ by less than 1.5 points, and the slope of truth on forecast is between 0.90 and 1.10 |
| **Y both years** | the gain is on the right side of zero in 2025 and in 2026 apart |

A model that holds B, H and Y replaces the present one. H alone: it may be shown as a fair price but changes no bet. Fails H: not shown.
Lines: total sets 2.5; total games 18.5 to 26.5; handicap -6.5 to +6.5; first-set games 8.5, 9.5, 10.5, 12.5; total points 110.5 to 190.5 by tens; aces for a player 2+, 3+,
5+, 7+, 10+, 15+, and for the match 5+, 10+, 15+, 20+. Best of three; aces and points also best of five, shown apart.

**What none of this can show.** There are no past prices here for anything but the winner. A better forecast is not a profit. Whether any of these
beats a bookmaker can only be learnt from live paper prices, and no public source we may use shows ace or total-point prices.

## Added 30 December 2026, 04:45 UTC, before the second look: the handicap mended
The handicap model failed mark H on 2025-26 by 0.01 points (1.51 at -6.5). The cause was found on 2022-24 alone (`work/hc1.py`): in every one of those
seasons the engine made big wins by the favourite 1 to 1.6 points too likely, mostly for men and strong servers. The mend, chosen on 2023-24 among six
ways (`work/hc2.py dev`): the same trees, then every line straightened, men and women apart, on the season just before. It is what the ace model
already does. **This is a second look at 2025-26 for this market**, so a pass counts for less than a first-time pass, and is to be written so
wherever it is shown. Same marks B, H and Y. There will be no third look: if it fails, the handicap stays off until live results can judge it.
