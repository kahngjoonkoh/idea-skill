# Testing the user's own idea

For the copy that does the work. Read `common.md`, next to this file, as well: it has the rules. `python3 RUN/kit/status.py RUN` prints the `common args` that every workflow call takes (written `...common` below).

1. Write the idea to `RUN/idea.md` in the user's words, completed only with what they said in the chat. Mark anything you had to fill in with "(assumed)". Do not improve it: they want to know whether it holds. Several ideas: one file each.
2. Fill `RUN/judge-brief.md`: the job and the resources. In section 3 put what the user said they already know, and that the checkers have to find the rest. Delete section 2, the topic gate, and the line about interests.
3. `python3 RUN/kit/collect.py RUN --mine RUN/idea.md`
4. `Workflow({scriptPath: "RUN/kit/check.js", args: {...common, own: true, groups: [{key: "mine", ids: ["D01"], hint}]}})`, save as `checks`. The hint says where to look: the older field it borrows from,
   the theory it may be equal to, the formula to recompute, whether the answer is forced by the setup. Then `python3 RUN/kit/blind.py RUN`.
5. `Workflow({scriptPath: "RUN/kit/second.js", args: {...common, own: true, ids: ["P01"]}})`, save as `second`, then `python3 RUN/kit/blind.py RUN --final`. A second, separate checker does this even if the first one refuted
   the idea: one helper should not end somebody's idea. If the user took the smaller test, status.py does not list this step: leave it out, and say in the report that only one helper looked.
6. Where the two disagree, look at the papers and scripts yourself and decide.
7. Write `RUN/RESULTS.md`: does it hold, in the first sentence; the strongest reason for and against; what is already published, with links and the passage; what the short test showed; the idea as it could stand now, with what
   changed (`RUN/final/P01.md` has it, unless the idea fell; after a smaller test `RUN/blind/P01.md`); the next cheap test and the result that would end it. Say what you could not check. No line in it names Claude or a tool as the author.
8. Close the run as in `common.md`.
