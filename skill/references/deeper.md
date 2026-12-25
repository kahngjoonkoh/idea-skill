# A deeper run

For the copy that does the work. Read `common.md`, next to this file, as well: it has the rules and the shape of the report. `lessons.md` holds what earlier runs taught: read it first, and `~/.local/share/idea/lessons.md` if it exists.

**The idea in short.** Three kinds of writer (IDEAgent's own loop, fresh writers with assigned directions, a plain prompt) write drafts from the
same brief and papers. Their drafts get shuffled ids. Every draft is attacked by one checker, every survivor by a second one who also runs a short
test and repairs it. Only then do three scorers rank them, without knowing who wrote what. The user gets the best N (`want` in run.json) of what survives.

**Workflow calls** take the `common args` that `status.py` prints (written `...common` below), plus what the step adds. After each one, save its result under the name given here.
save.py does no bookkeeping in this kind of run: the scripts to run next are in the steps.

## Steps

1. **Start.** The run folder is there (git ignores it), with the number of drafts per writer in run.json under `split`. A chat that was already open may not know the light helper type yet; the workflows then say so and use the ordinary one.

2. **Brief.** Fill `RUN/brief.md`, 150 to 300 words: the only thing that tells the writers the topic. Say what must be at the centre of every
   idea and what does not count. Name every field the user named, because each gets at least one direction. Give interests as starting points in general terms, with no
   private or project details. Put tools and hardware under what is available; they are not the theme. Do not list ideas they already have here (see lessons).

3. **Scan.** Cut the topic into 6 to 9 corners that would be written about by different people, including the older field the topic borrows from. A corner looks like
   `{key: "resettling", ask: "How coral larvae settle again on a bleached reef, and what decides which reefs recover"}`. The topic and
   the asks can end up in search queries, so keep private detail out of them.
   `Workflow({scriptPath: "RUN/kit/scan.js", args: {...common, topic, facets: [{key, ask}, ...]}})`, save as `scan`, then `python3 RUN/kit/papers.py RUN`, which fetches
   every true title and abstract, flags wrong IDs and writes `RUN/scan.md`. If a corner failed, run scan.js again with only that corner and save it as `scan` again: it adds to the first scan. Read all of Disputed and Established, then the papers corner by corner. Choose 25 to 35 papers
   spread over the corners, with both sides of the disagreements: `python3 RUN/kit/papers.py RUN ID ID ...`
   Good questions come from results that conflict or surprise, seldom from papers that announce a tool.

4. **Judge brief.** Fill `RUN/judge-brief.md`: the job, the interests as in the brief, a topic gate of three pass/fail lines, what is established and what is disputed (ten or so lines each from `scan.md`,
   with IDs whose titles you have seen there), and resources. No writer sees this file. If the user already has ideas on this topic (the project's notes, the places named in `~/.local/share/idea/me.md`, earlier runs in
   `log.py --list`), put them in `RUN/on-the-table.md`, one line each: the question and the mechanism. Only the first checkers read it. If `~/.local/share/idea/choices.jsonl` holds ideas the user kept
   or dropped, add the reasons to the interests paragraph: they inform the interest_fit mark and nothing else.

5. **Build and look.** `python3 RUN/kit/build.py RUN --name "Topic"`, then `python3 RUN/kit/step.py RUN 1` and read `RUN/gen/asks/r001-0.md`. Paper 1 must be your brief and the
   rest the papers you chose, with real abstracts. If something is wrong, fix the file and run both commands again. After the first draft the input is fixed.

6. **Write.** Start both in one message; they do not see each other's ideas:
   - `Workflow({scriptPath: "RUN/kit/generate.js", args: {...common}})`, save as `generate` (this only logs the cost; the drafts are on disk).
   - `Workflow({scriptPath: "RUN/kit/fresh.js", args: {...common, keep: FRESH, plain: PLAIN}})` with the numbers from `split`, save as `fresh`.

   If generate.js stops early, read `RUN/gen/steps.log` too. Read IDEAgent's first draft as soon as it exists; to be woken, run this in the background:
   `bash -c 'for i in $(seq 120); do ls RUN/gen/calls/ideator-*.answer.txt 2>/dev/null && break; sleep 10; done'`. If it is off topic or thin, stop both workflows with TaskStop, delete `RUN/gen`,
   fix the brief and go back to step 5. Otherwise leave them alone.

7. **Collect.** When both are saved: `python3 RUN/kit/collect.py RUN`. It gives the drafts shuffled ids. Who wrote what is in `RUN/key/`; leave that closed until table.py opens it,
   because hints and groups that follow the writer would spoil the comparison. Read every draft, and try the formulas you can test in a minute or two on a CPU, through limited.sh.

8. **First check.** Group drafts that share literature, two or three to a group, and give each group a hint: which other field to search, which older theory the model may secretly
   be equal to, which formula to recompute, whether the expectation is forced by the setup, which two may be the same idea.
   `Workflow({scriptPath: "RUN/kit/check.js", args: {...common, groups: [{key, ids: ["D01", "D04"], hint}, ...]}})`, save as `checks`, then `python3 RUN/kit/blind.py RUN`. It names
   any draft whose checker failed: run check.js again with only those, save as `checks` again (it adds), and run blind.py again. If nothing survived, skip steps 9 and 10 apart from table.py, and say so
   plainly in the report: the reasons are then the result.

9. **Second check and short test,** for every survivor and not only the favourites: `Workflow({scriptPath: "RUN/kit/second.js", args: {...common, ids: ["P01", ...]}})`, save as `second`, then
   `python3 RUN/kit/blind.py RUN --final`. Missing ones: the same way as in step 8. Read what it prints. If an idea falls, look at the reason yourself: a paper that does not say what is claimed, or
   a script that tested something else, does not count. Then change its `stands` in `RUN/second.json`, note it for the report, and run the command again.

10. **Score.** `Workflow({scriptPath: "RUN/kit/score.js", args: {...common, ids: [...]}})` with the ids blind.py printed, save as `scores`, then `python3 RUN/kit/table.py RUN`. It sorts the ideas into
    strong, good but smaller, and not ready, suggests a bold pick, lists what was dropped and why, and says for the first time who wrote what. `RUN/ranking.json` holds, per idea, the repaired text
    (`final`), its closest papers, the scores, the short test and what each checker changed.

11. **Settle.** Read the second check of every idea you would put on top. Where the two checkers disagree, read both scripts in `RUN/scratch/` and run both versions yourself. Then set your own order. If you
    test one idea further, test its neighbours too: the untested one otherwise looks better than it is.

12. **Report and close,** as in `common.md`. Add one table of all scored ideas, in the scorers' order: rank, title, score out of 24, short test, one-line weakness, writer. The numbers per writer are too small to prove anything.

## IDEAgent

- Never use `claude -p` or an API key as the model behind it.
- It stays at its pinned version, unedited. The driver relies on its internals.
