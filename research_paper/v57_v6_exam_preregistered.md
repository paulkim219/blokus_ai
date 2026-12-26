# Exam of the v5.7 and v6 candidates on fresh seeds (26 December 2026)

Approved by Paul on 26 December. Written before any game of the exam. Earlier results: [M13](v6_m13_first_games_results.md).

**Players, unchanged since M13** (file checksums start with):
- `A` Pro, v5.6 (`0a17f576`).
- `OD` v5.7 candidate: Pro's search on turns 4–8, then a second look at its top five by `v6b`, 3 lines; v5.6's opening (`bc196865`).
- `P` v6 candidate: `v6b` lists 16 moves on turns 4–8 and gives the best 6 a second look, 3 lines; Pro's search from turn 9; v5.6's opening (`a12b9fb3`). It plays as it is: its time saving is not spent.

**Games.** The three players on the same seeds, four games a seed, one Pentobi process a seat, no random opening moves.

| Machine | Level | Seeds | Blocks |
|---|---|---|---|
| Mac | L7 | 400: 133,000,000–399 | 50 seeds, order of the players rotates |
| PC | L8 | 50: 133,010,000–049 | 25 seeds, order rotates |

Expected: about 9 hours on each machine. Thinking is a fixed amount of work a move, so the load on a machine changes the time, not the strength.

**Rule, for each candidate alone, on the point estimate against `A`:** it passes if it is **above 0 at L7 and not below −2 at L8**. Intervals, first places and the four colours are reported beside it.

**Also reported, no rule:** `P` minus `OD` at both levels; each candidate pooled with its M13 blocks at L7 (200 seeds) and `P` at L8 (35 seeds), marked as pooled. Expected error: about 0.4 at L7 and 1.1 to 1.2 at L8, so L8 can only show a large loss.

**Reading.** Once, when all games of a level are complete. No look at scores before, only at the number of games. If a machine fails and cannot finish, the largest set of seeds complete for all three players is read and named as such.

**After it.** A pass is a result on paper. Merging, naming a release or putting it in the app needs Paul's word.

## Log

- **10:42** both machines started.
- **10:45** the PC's first block stopped before any game had finished: 16 games at once at L8 need about 27 GB for Pentobi alone, the PC has 24. Restarted at 10:45 with 10 games at once (about 21 GB in use, 3 GB free). Same seeds and settings; the number of games at once does not change the strength.
- While checking the start I saw the Mac's running score of `A` after 8 games in its log. No candidate had played. Later checks count games only.
- **16:12** the PC's exam was restarted by other work on that machine with 5 games at once, to share the processor. Settings and seeds unchanged.
- **16:49** Paul needs the PC for another job: the exam there was stopped with 505 of 600 L8 games done. All were copied to the Mac (same checksum). The last block, `A` on seeds 133,010,025–049 (5 of 100 games done), is finished on the Mac after the L7 games. No score of a candidate had been read. The machine does not change the strength (fixed work a move).
