# A standard or a smaller run

For the copy that does the work. Read `common.md`, next to this file, as well: it has the rules and the shape of the report.

**The idea in short.** A funnel with the cheapest filter first. The user typed `/idea TOPIC NUMBER`; without a number they get 5. For N ideas, 2N short drafts are written: by fresh writers who each get a different place to start, and one or two with a plain prompt. One quick check
per draft looks for the published paper or the fatal flaw. The best N + 2 get a second check by another helper, who also runs a short test and repairs the text. Three scorers, who know neither the writers nor the
checkers' opinions, put what is left in order, and the user gets the best N. As soon as fewer than N are left, one top-up round writes twice the missing number. If it is still fewer after that, the user gets what
survived. A smaller run stops after the quick check.

## Steps

1. **Before the first call: what exists already.** If `python3 RUN/kit/log.py --list`, the project's own notes or the places named in `~/.local/share/idea/me.md` show earlier ideas on this topic, write them to `RUN/on-the-table.md`, one line each: the
   question and the mechanism. The writers do not see them; the helper who hands out directions and the quick checkers do. Nothing there: skip this. status.py does not list this step.
2. **Run the funnel.** `python3 RUN/kit/status.py RUN` prints the next step as `call:` and what to do with its result as `then:`. Make the call exactly as printed, end your turn, and when you are woken run `then:` with the path from the
   notification. That saves the result, does all the bookkeeping and prints the next call. Go on until it says `next: report`. The calls are quick.js (look around, write, check, choose), quick.js again if a top-up round is due, second.js
   and score.js. Who goes on, and how many, is worked out for you, also when a top-up brought too little.
3. **Look at what falls.** After second.js the bookkeeping prints why an idea fell. A paper that does not say what is claimed, or a script that tested something else, does not count: then change its `stands` in `RUN/second.json` from
   "falls" to "stands after changes" (its test and repairs are in there all the same), note it for the report, and run `python3 RUN/kit/save.py RUN second`, which takes the change over.
4. **Settle.** After score.js the bookkeeping prints the table: the scorers' order, a line where the N end, what was dropped and why, and a suggestion for a bold pick. `RUN/ranking.json` holds, per idea, the repaired text (`final`), its closest
   papers, the scores, the short test and what each checker changed. Read the second check of the best N + 2. Where the two checkers disagree, read both scripts in `RUN/scratch/` and run both versions yourself. Then set your own order.
   If you test one idea further, test the ones ranked right above and below it too: an untested one otherwise looks better than it is.
5. **Report and close,** as in `common.md`.

**A smaller run** has no second check and no scores, so there is no ranking.json. `RUN/quick.json` holds everything: per round, `order` is the order (best first), `results` the ideas as they stand after their check, and `reasons`
what speaks for each and what holds it back. The report says plainly that each idea had one quick check, so these are leads and not findings, and that testing one of them (`/idea test`) is the next step.
