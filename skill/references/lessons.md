# What earlier runs taught

Measured and learned in December 2026 with Claude Opus 5.6, unless another model is named; the run of version 1.0 used Claude Opus 5.5. This file comes with the skill and is replaced when the skill is updated.
What your own runs teach goes into `~/.local/share/idea/lessons.md`, which updates leave alone; read that one too if it exists.

## Times and costs

`scripts/estimate.py` works out the time and the share of the week that the user is asked about. It reads the table below, and the step times that
save.py and log.py write to `RUN/costs.jsonl` in finished runs; once five helpers of a kind have been timed there, it goes by those alone. So after a
run there is nothing to update here by hand. If you correct a number in the table, keep its columns.

"Price" counts tokens by what they cost, in fresh input tokens (output 5, cache writes 1.25 to 2, cache reads 0.05), because raw token counts mislead.
On the Ultra plan (formerly Max 20x) 1% of the week is 5.3 to 8 million of it. That comes from one long run, which took about 16 million and 2 to 3%; other work was going on at the
same time, so it is rough. For other plans estimate.py scales it by their published weekly usage: Max has 5 times Pro's, Ultra 10 times (claude.com/pricing, 26 December 2026).
log.py notes the weekly meter before and after every run, and estimate.py lowers the share if the meter moves less than the price suggests.

### What each helper took

| Helper | Level | Minutes, one number per helper | Thousand tokens each | Price each, million | Measured where |
|---|---|---|---|---|---|
| look | medium | 2.1 2.8 1.9 1.3 1.0 0.9 1.3 3.7 | 214 | 0.3 | three short runs; the first run of version 1.0 |
| directions | medium | 0.3 1.0 0.9 | 15 | 0.04 | version 1.0; the other two in the long pipeline, at high; the price is a guess |
| writer | medium | 0.5 0.5 0.4 0.5 0.4 0.4 0.6 0.4 0.4 0.3 0.4 0.4 0.5 0.4 1.1 0.5 | 11 | 0.03 | the short runs and version 1.0 |
| quick check | medium | 3.3 8.6 23.0 5.1 2.1 8.9 5.6 | 168 | 0.42 | the short runs and version 1.0, two or three drafts each |
| chooser | medium | 0.1 0.2 0.2 0.2 | 11 | 0.02 | the short runs and version 1.0 |
| second check | medium | 8.5 5.7 16.7 7.4 13.4 21.1 5.3 32.7 | 221 | 0.5 | the first two in version 1.0; the others are borrowed: long first checks of two drafts each at this level |
| scorer | medium | 1.3 1.3 1.5 | 59 | 0.1 | version 1.0, four ideas each |
| first check | medium | 16.7 7.4 13.4 21.1 5.3 32.7 | 223 | 0.5 | two drafts each |
| scan | medium | 2.0 4.3 1.8 2.6 4.1 1.5 2.0 1.7 1.5 9.9 11.4 1.6 1.9 2.1 2.3 4.6 0.3 4.8 2.6 2.8 5.5 2.0 4.1 4.9 2.8 4.1 2.1 4.2 | 189 | 0.25 | three long runs |
| fresh writers | xhigh | 8.5 | 564 | 1.2 | all 19 helpers together |
| IDEAgent draft | xhigh | 4.1 7.7 | 456 | 0.45 | ten drafts in 41 min with writers at high, five in 39 min at xhigh |
| first check | xhigh | 40.9 30.0 16.1 44.6 39.5 | 178 | 1.0 | two drafts each |
| second check | xhigh | 40.4 20.4 12.5 | 128 | 1.0 | two ideas each |
| scorer | xhigh | 6.1 6.8 6.7 | 190 | 0.3 | eight ideas each |
| fresh writers | max | 33.6 | 546 | 1.5 | prices at max are guesses |
| IDEAgent draft | max | 29.3 | 459 | 0.8 | five drafts in 2 h 27 |
| first check | max | 183.1 118.9 92.8 93.1 58.1 102.5 73.2 | 293 | 2.3 | one or two drafts each |
| second check | max | 60.7 56.8 61.5 71.4 | 293 | 2.0 | two ideas each |
| scorer | max | 24.4 34.6 30.7 | 233 | 0.6 | eight ideas each |
| own work, standard | medium | 2.4 7 10 | 0 | 0.4 | version 1.0, two ideas; the short runs, five ideas |
| own work, smaller | medium | 7 10 | 0 | 0.4 | two short runs of five ideas |
| own work, deeper | xhigh | 30 44 | 0 | 1.2 | the long runs |
| own work, test | medium | 2.4 7 10 | 0 | 0.3 | a guess: as in a standard run |

"Own work" is what the copy of the chat does itself between the steps and for the report.

### Whole runs

The first row is version 1.0, the others are from before. A short run was two searches, one writer per idea, one check and one ranking; the long pipeline is today's deeper run.

| Run | Helpers | Time |
|---|---|---|
| version 1.0, two ideas from four drafts, with Claude Opus 5.5 | 15 | 27 min: search 4, directions and drafts 1, quick check 9, second check 9, scores 2, own work 2. 1.3 million tokens; the weekly meter, which other sessions move too, rose by one point on Ultra. All four papers it cited exist. |
| long pipeline, ten IDEAgent drafts, checks at xhigh | 160 | 2 h 20, and about half an hour of the session's own work |
| short run, two ideas | 9 | 9 min |
| short run, five ideas | 10 | 26 min, 36 with the report |
| short run, five ideas | 10 | 7 min, 14 with the report |
| long pipeline, twelve drafts, everything at max | 126 | 8 h: scan 6 min, IDEAgent's drafts 2 h 27 (the other writers 34 min beside it), first check 3 h 03, second check 1 h 10, scores 35 min |

- **One slow helper sets the time.** Helpers work side by side, so a step takes as long as its slowest one: quick checks took 2 to 23 minutes. A run with fewer ideas is therefore cheaper, but not much shorter.
- **Working in a copy of the chat (a fork).** Tried: a short run, and a long run of eight hours with waits of up to three hours; the copy was woken by itself each time. Not tried: closing the chat in between. If that
  goes wrong, `status.py` shows how to go on.
- **The light helper type** starts at about 4,000 tokens instead of more than 30,000. It works inside workflows, also with answers in a fixed form (87 helpers in one run). If one gives no answer, the workflow asks the
  ordinary helper. A chat that was open before the type was first installed did not know it, and the workflow carried on with the ordinary helper, as it should.
- **At most 16 helpers of a workflow run at a time** (fewer on a small machine); the others wait their turn.

## Effort levels

Measured in December 2026: the same six drafts and the same first check, at different levels. Two graders read the reports without labels and listed 92
real, serious problems between them.

| Level | Real problems found | Same verdict as the graders | Price | Time per checker |
|---|---|---|---|---|
| xhigh, with hints | 70% | 6 of 6 | 3.0M | 16 to 45 min |
| medium, with hints | 59% | 5 of 6 | 1.35M | 7 to 17 min |
| medium, no hints | 64% | 5 of 6 | 1.7M | 5 to 33 min |
| low, no hints | 55% | 4 of 6 | 1.85M | 13 to 20 min |

- **Standard runs and tests use medium.** Low is no bargain: it cost more than medium, because it worked in more small steps, and it found the least.
- **Cheaper checks throw out more.** Every wrong verdict at medium and low was a refusal of an idea that still had a smaller question in it. The checkers are now told to look for the part that is still
  open first (added after this test, effect not measured).
- **Two medium checks by different helpers found about as much as one check at xhigh** (74% against 70%), for the same price. That is what the standard run is built on.
- Six drafts, one topic, one run per level: a first reading, not a law. `high` was not measured.

## Lessons

- **Limit what the helpers' scripts may take.** One checker's simulation took 16.4 GB. The machine ran out of memory and the whole run was killed, although its instructions said 2 GB: nothing enforced them. Now
  `limited.sh` does, per script. One limit shared by all scripts was tried and dropped: two scripts that hit it together froze each other instead of one being stopped. Since several can run at once, each is marked to be
  the first to go if the machine still runs short.
- **The funnel is new, so look at its joints after the first real runs.** In the three short runs 11 of 12 drafts passed the quick check, so the choice of who goes on is really made by the one reader who puts them in
  order. Compare that order with the scorers' at the end: if they agree, fewer than N + 2 may do; if they do not, that reader is the weak spot.
- **The brief decides the topic.** IDEAgent never shows a model the topic name. Without a brief as paper 1,
  1 of 10 ideas mentioned the topic; with one, 10 of 10 did.
- **A field named in the brief can still get no idea.** This is what the fresh writers with assigned directions are for. In one run the brief named a field and the pool held four papers on it, yet none of the
  ten drafts was about it. If the user names a field, compare the drafts with the request, and say in the report what is missing.
- **No refinement.** Revisions made ideas longer and lowered how doable they were in 7 of 9 cases, so accepted drafts are
  not refined. IDEAgent still gives a draft that narrowly misses a gate one repair. `auxiliary_attempt_limit: 0` in the settings that build.py writes would switch that off; no run has tried it.
- **IDEAgent's own gates separate ideas poorly.** Nearly every draft passes. Use them to catch broken or duplicate
  drafts, and let the checks and blind scores do the ranking.
- **IDEAgent's soundness marks are not useless either.** Research drafts that were later refuted had the lower mark in 88% of comparisons (only five
  refuted drafts). In 46 of 49 drafts its five votes lay within one point of each other, so three votes are enough; with three, two low votes reject a draft.
- **Do not show the writer a list of ideas to avoid.** Two runs side by side: the one without the
  list produced the better top ideas. Repeats are caught later, by the checkers.
- **One long run beats several short ones.** IDEAgent's writer sees its earlier drafts only within a run, so
  parallel runs repeat each other (4 of 20 ideas had to be merged).
- **The model drives the writer's time, not the effort setting.** The slow drafts (13 to 15 minutes) and the fast ones (a little over 2) were both written at `high`: the slow
  ones by Fable 5.2, the fast ones by Opus 5.6. What effort does to the drafts themselves has not been measured.
- **The second check is not optional.** In one run every one of the best six ideas had a loophole that the first
  check and three scorers had missed. So the smaller run, which has only one check, gives leads and not findings.
- **Expect predictions that cannot fail.** IDEAgent's instructions prefer mechanisms that are correct by design. In one run
  the headline prediction of most of the ten drafts turned out to be forced by the setup, or to be an old rule
  under a new name; two were refuted and eight cut down to the part still open. The brief template now asks for an expectation that
  does not follow from the setup (not yet tested), and the checkers are the real safeguard.
- **Hints make checks cheaper; whether they make them better is open.** At medium effort, checks with hints cost a fifth less but found no more (59% against 64%).
- **What a good hint says.** Try the drafts' formulas yourself first. Then name, for each draft, the older theory its
  model may secretly be equal to, and ask whether the expectation is forced. That is how checkers found that one "new" mechanism was a known optimisation
  algorithm, and another an old rule from a different science.
- **Let the checkers simulate.** Toy versions on a CPU settled more than the literature did, and overturned expectations
  that read well, including one the session itself had half confirmed.
- **Two checks can use one name for two tests.** In one run the two rounds got opposite results for the control the
  top-scored idea relied on. The first had run a variant, and the idea's text quoted its number as if it were the described test.
  Checkers now have to name the script behind each number, and the second checkers open it.
- **A ten-minute test can overturn the scores.** The scorers' favourite dropped to second after its first cheap test: much of its headline effect came from one side
  simply learning faster than the other. So now every survivor gets a short test of about the same size, before scoring.
- **No Semantic Scholar key is needed.** It refuses most requests without one, but arXiv and OpenAlex found 81 of 82 papers.
- **Scorers bunch.** Totals sat between 16 and 22 of 24. The forced ranking and the reasons say more than one point of difference.
- **Ideas that are not research need other prompts.** The search, the prompts and the score sheet here all assume a research question.
- **Mix real cases with known outcomes into the blind deck.** It shows what the readers' ranking is worth (they put a real success above a real
  failure in 74% of pairs) and gives an absolute verdict that a score out of 24 hides.
- **Test the repairs too.** Of five proposed fixes rerun, two held, one needed a stronger setting, one had a price, and one only swapped a simple habit for another.
- **Check that a comparison is not with itself.** A "perfect" strategy written to test a repair was limited by a cap that decided all of its choices.
  Count how often the two sides choose differently.
- **Write the rule for moving ideas after the second check before reading any of it**, cut-offs included. Setting them later has to be disclosed.
- **Search once more after the checks, with the web search in extended mode.** In one run it found a paper that no checker had seen. Paper indexes such as alphaXiv hold little from
  fields that publish in conference proceedings, so there the web search is not a spare. Abstract-only finds go into the report as leads and carry no weight in the order.
- **One unknown number can sit under most of the ideas.** In one run six of eight plans leaned on the same one, each with its own guess, up to forty times apart. Look for it right after the first check, estimate it once from data at
  hand, and run every idea's toy again with that value. It broke one plan, weakened another and strengthened two, and the scorers had not known it. All three of them asked for that measurement first.
- **Run one and the same analysis on real and on simulated data.** A checker and the session read opposite things from the same data until one script with one correction treated both alike.
- **Write a pass mark before every test of your own, too, and report the failures.** Two of three marks the session set for its favourite failed. The first reason it gave for the order leaned on something that had already been
  in the text the scorers read; a reviewer caught that.
- **"Against the idea" needs a second word.** In one run seven of eight short tests came back "against", nearly always because a rule or set-up in the plan failed and was then repaired, not the central claim. The
  ordering rule had to be read one way or the other. Ask the checkers to say which of the two it was.
- **Eight ideas make a long report.** The first version had 4,900 words. State each stop rule once, in the idea it belongs to, and put the answer and the first step on top.
- **What the second kind of writer is worth.** The fresh writers follow "El Agente Creativo" (Zhang et al., 2026, arXiv 2612.21016). In that paper, with Claude, a model judge preferred the full
  system's ideas to IDEAgent's 59% of the time at 38% of the cost; in a separate test, marked by a GPT model with IDEAgent's own criteria, they were less sound and less clear. The full system adapts its directions as ideas come in. Here all
  of them are handed out at the start, and in the paper that version lost to the full one (by 16 points on average; by 11 with Claude, where chance is not ruled out). The paper wrote thirty short ideas and kept three. The best three of only eight
  were still preferred to the best three of thirty that one agent had written alone (with Claude, 93% of the time), but the writers of those eight had no directions of their own. Few ideas with directions, as here, are untested, and so are fewer than
  thirty against IDEAgent.
  `~/.local/share/idea/writers.jsonl` collects how each kind of writer does, run by run. Judge it after several runs, not one.
