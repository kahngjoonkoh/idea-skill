# /idea

A skill for [Claude Code](https://code.claude.com/docs/en/skills) that finds research ideas on a topic. Groups of helpers write short drafts, other helpers try to knock each one down, and you get the few that are left: in order, each with the closest published work and a cheap first test.

You can also give it an idea of your own, and it tries to break that one.

## What a run looks like

You type a topic and how many ideas you want:

```
/idea sparse attention 5
```

It asks once before anything runs:

> **Look for 5 research ideas on “sparse attention”?** Helpers write 10 drafts and try to knock each one down. Up to 7 of them then get a second check and a short test, and you get the best 5 in order. Estimate: 40 to 70 minutes and about 0.8% of your weekly limit. 12% of the week is used so far; it starts again Jan 5, 4pm. For another number of ideas, go to the last line and type it there.
>
> - **Start (Recommended)**: 5 ideas from 10 drafts, checked twice and tested. 40 to 70 minutes, about 0.8% of the week.
> - **Deeper, slower run**: 5 ideas from 12 drafts: a wider paper search, a third kind of writer, longer checks. 2.5 to 3.5 hours, 2 to 4% of the week.
> - **Smaller, faster run**: 3 ideas from 6 drafts, checked only once: leads to look into. 20 to 35 minutes, about 0.3% of the week.
> - **Don't start**

Claude Code adds a last line under the options for an answer of your own: "Type something else" in the terminal, "Other" in VS Code. A number typed there counts as a yes for that many ideas. Go to that line first: in the terminal, a number that begins with 1 to 4 picks the option with that digit if you type it straight away. The percentages here are for the Ultra plan; on a smaller plan the same run takes [a bigger share](#time-and-cost).

After a yes it works in the background, and your chat stays free. For N ideas it writes 2N drafts and looks at the best N + 2 a second time. For 5 ideas, 25 helpers take part:

| Step | Helpers | What they do |
|---|---|---|
| Look around | 2 | search for what is new and surprising, and for what is settled or disputed |
| Directions | 1 | gives every writer a different place to start |
| Write | 10 | one short draft each; nobody sees another's. Two of them get only a plain prompt, for comparison |
| Quick check | 4 | look for the paper that already answers it, or the fatal flaw |
| Choose | 1 | puts the survivors in order; the best 7 go on |
| Second check | 4 | other helpers check the facts, search again, run a short test on the CPU and repair the text |
| Score | 3 | rank what is left, without knowing who wrote what or what the checkers thought |

If fewer than 5 are left at any point, one more round writes twice the missing number (that takes longer than the estimate says). If it is still fewer after that, you get what survived, and it says so.

The smaller run stops after "Choose". The deeper run is a longer route: more helpers search for papers, a third kind of writer, IDEAgent, joins the two above, and the checkers think longer.

At the end there is a short answer in your chat and a report, `RESULTS.md`, in the run's folder. For each idea it says what the question is, why nobody knows the answer yet (with the closest papers linked), what to expect and what else could be true, what the short test showed, and which cheap test to do next and which result would end the idea.

## Commands

| You type | What happens |
|---|---|
| `/idea TOPIC NUMBER`, like `/idea sparse attention 8` | that many ideas, 2 to 20 |
| `/idea TOPIC` | 5 ideas |
| `/idea test MY IDEA` | two helpers, one after the other, try to break your own idea; you hear whether it holds |
| `/idea continue` | an unfinished run in this project goes on where it stopped, for example after a restart; if there are several, the newest |
| `/idea list` | your earlier runs |

The number may stand anywhere, also as a word: "eight ideas on sparse attention". A number that belongs to the topic ("ImageNet 1k", "the 3-body problem") is not a count, and "test-time compute" is a topic, not a test. Claude decides that, and the question shows how it read your request, so you can correct it there.

## Install

### What you need

- **Claude Code 2.1.232 or later** (`claude --version`), signed in with a paid plan or an API key. The skill runs its helpers as [dynamic workflows](https://code.claude.com/docs/en/workflows) (since 2.1.154) and hands the work to a copy of your chat, a [forked subagent](https://code.claude.com/docs/en/sub-agents) (on by default since 2.1.232 in the terminal and since 2.1.302 in the desktop app and VS Code; where it is off, the run works in the chat itself). From 2.1.271 on, the helpers that only write or sort start without your CLAUDE.md files, which costs less. Tested with 2.1.358. **On the Pro plan, first turn on "Dynamic workflows" in `/config`;** while it is off, the skill can only say that it can't run.
- **Python 3.10 or later**, as `python3`. No packages.
- **Linux.** That is where it is tested. It is written to run on macOS and in WSL as well, but nobody has tried; on macOS nothing enforces the memory limit for the helpers' test scripts.
- Optional: [alphaXiv](https://www.alphaxiv.org/docs/mcp), a better paper search than the open web. Connect it in claude.ai, or run `claude mcp add --scope user --transport http alphaxiv https://api.alphaxiv.org/mcp/v1` and sign in with `/mcp` in Claude Code. Without it the helpers search the web and read arxiv.org.
- Only for deeper runs: git, about 420 MB of disk (570 MB without uv), and [uv](https://docs.astral.sh/uv/) or Python's own venv module (on Debian and Ubuntu the package `python3-venv`). The first deeper run downloads [IDEAgent](https://github.com/declare-lab/IDEAgent) and its
  Python packages into `~/.local/share/ideagent`.
- Only for the [self-tests](#self-tests): Node.js.

### The skill

```sh
curl -fsSL https://raw.githubusercontent.com/kahngjoonkoh/idea-skill/main/install.sh | sh
```

It copies the newest version of the skill, with its licence and [NOTICE](NOTICE), to `~/.claude/skills/idea` and does nothing else: it asks nothing and needs no sudo. If you set `CLAUDE_CONFIG_DIR`, that folder takes the place of `~/.claude` here and below. A skill of that name that is there
already is moved to `~/.claude/skills-retired/idea-DATE`, not deleted. From a checkout, `./install.sh` installs that checkout instead.

Then open Claude Code in a project folder and type `/idea sparse attention`. Sessions that are open notice the new skill by themselves; if the command is not there, type `/reload-skills`.

**Permissions.** The helpers search the web and write and run small Python scripts, with the rights that you give Claude Code. They are told to change nothing outside the run's folder, but nothing except Claude Code's own permissions enforces that. In
[auto mode](https://code.claude.com/docs/en/permission-modes) you confirm once, the first time a workflow ever starts, and a run needs you no more unless something looks risky. In manual mode you are asked at each of its workflows (three in a normal run) and for each tool you have not allowed, and the run
waits until you answer.

**If you are an agent installing this for someone,** check the two versions, run the line above, and, if Node.js is there, run the [self-tests](#self-tests); they call no model and end with "all passed". Don't start a run to try it out: it uses part of your user's weekly limit, and the question before it is theirs to answer. On a Pro plan, tell them about the switch in `/config`.

### Update

Run the same line again. Your runs, your list of runs and your `me.md` stay as they are.

### Uninstall

```sh
curl -fsSL https://raw.githubusercontent.com/kahngjoonkoh/idea-skill/main/install.sh | sh -s -- --uninstall
```

From a checkout: `./install.sh --uninstall`. It asks nothing, names each thing it removes, and removes only what was installed: the skill, the old versions that updates moved to `skills-retired`, a small helper type that the first run put in `~/.claude/agents`, and
IDEAgent, if a deeper run fetched it. Somebody else's skill of the same name stays, and so does a copy of IDEAgent that you got yourself or have changed.

If you changed the skill's own files, copy them first: your changes go with it, also those in `skills-retired`. After a deeper run, IDEAgent's Python packages (about 400 MB) stay in the cache of uv or pip, and with uv perhaps also a Python 3.12 (about 100 MB). `uv cache clean` or `pip cache purge`, and `uv python uninstall 3.12`, remove them, for all your projects.

What you made stays too. Your list of runs, the reasons you gave and your `me.md` are in one folder, and this deletes it:

```sh
rm -rf ~/.local/share/idea
```

The runs themselves are in the projects where you started them, in `idea-runs/` (or in `runs/`, if the project has such a folder). Each has a `.gitignore` of its own, so git leaves it alone. Delete them too if you want nothing left.

## About you: `me.md`

If the file `~/.local/share/idea/me.md` exists, the skill reads it before it starts. Put in it what it should know about you, in your own words:

```markdown
Notes: ~/notes/ideas.md lists the ideas I already have.
Interests: how animals find their way; cheap sensors; why teams stop talking
What I have: two people, weekends; a laptop; public data
IDEAgent: ~/src/IDEAgent
Rules for helpers: never touch ~/photos
```

Two labels are read by a program, so keep them at the start of a line: `IDEAgent:` names a copy you already have (at commit `86ff58f`, with its packages in `.venv`), and `Rules for helpers:` is added to what every helper is told. The rest is for Claude,
which also reads the notes you name there when it looks for ideas you already have. The file stays on your computer, and the skill is told to keep private detail out of search queries.

## Time and cost

| Run | Time | Ultra | Max | Pro |
|---|---|---|---|---|
| 2 ideas | 30 to 60 minutes | about 0.5% | about 1% | 4 to 7% |
| 5 ideas | 40 to 70 minutes | about 0.8% | 1 to 2.5% | 6 to 12% |
| 5 ideas, deeper | 2.5 to 3.5 hours | 2 to 4% | 4 to 8% | 20 to 40% |
| 3 ideas, smaller | 20 to 35 minutes | about 0.3% | about 0.6% | 2 to 5% |
| 20 ideas | 1 to 2 hours | 2 to 4% | 3 to 7% | 15 to 35% |
| a test of your own idea | 20 to 50 minutes | about 0.2% | about 0.4% | 1.5 to 3% |

The percentages are of a plan's weekly limit; Ultra is the plan that was called Max 20x. Paying per token, 5 ideas cost about as much as 5 to 6 million input tokens at your model's price.

The helpers run on the model of your session, and the table was measured with Opus. On Fable, which costs about twice as much, searching and simple judging go to Opus and the share is about double. In a deeper run the small helper that starts IDEAgent's steps always runs on Haiku.

**These are estimates.** One run of this version has been timed so far, in December 2026 with Claude Opus 5.5: 2 ideas took 27 minutes, with 15 helpers and 1.3 million tokens, and on Ultra the weekly meter, which shows whole percents, rose by one
point. The table would have said 30 to 60 minutes. The rest is put together from single helpers timed in earlier runs that month, with Claude Opus 5.6 on the same plan, and the share is rough. For Max and Pro it is scaled by the weekly usage in
[Anthropic's price list](https://claude.com/pricing) (Max 5 times and Ultra 10 times that of Pro, read on 26 December 2026). For Team and Enterprise there is no such figure, so the question says that the share is not known. Every number and
what it rests on is in [lessons.md](skill/references/lessons.md).

One slow helper sets the time of a step, so fewer ideas are cheaper but not much faster. The smaller run is faster because it leaves out the second check and the scoring. Pro, Max and Team also have a five-hour limit, and an Ultra account has a temporary one until it is verified; a run can hit it. In the terminal (since 2.1.271) and in the desktop app (since 2.1.319) Claude Code then usually waits for the reset if the session stays open; otherwise `/idea continue` picks the run up.

## What it keeps

Everything it saves stays on your computer. Each run's folder holds the drafts and the report, how long each step took, how many tokens it used, and how far your weekly limit moved. `~/.local/share/idea/` holds the list of your runs (topic, best
titles, folder), the ideas you kept or dropped and why, how the kinds of writer compare, what the runs taught about the method, and your `me.md`.

It uses the times and token counts for one thing: better estimates before the next run. After your first runs, the question goes by those. From Claude Code's own `/usage` it takes how much of the week is used, also for a model with a limit of its own, and when the week starts again; these are saved with the run. From
`claude auth status` it takes the name of your plan, or whether you pay per token; that is not saved. Whatever else those two print is neither used nor saved.

Nothing is sent to the author of this skill. What does leave your computer: what any Claude Code session sends to Claude; the helpers' searches, on the web and at alphaXiv if you have connected it; and the IDs of papers it looks up at arXiv,
OpenAlex and Semantic Scholar, without your name or your computer's (like any website, they see your internet address). The first deeper run also downloads IDEAgent from GitHub and its packages from PyPI. To delete it all, see [Uninstall](#uninstall).

## What it can't do

- **It can't prove that an idea is new.** The helpers say what they searched and what they did not find. Language models are shaky judges of novelty: in [one study](https://arxiv.org/abs/2610.02022), a small change of wording changed more than half of a judge's verdicts.
- **Its order is an opinion, not a forecast.** When 43 researchers [carried out ideas](https://arxiv.org/abs/2506.20803), the AI-written ones lost 2 points of 10 against their scores on paper, the human ones 0.6.
- **Its helpers share blind spots,** because they are one model. More models would help little: [eight from eight families](https://arxiv.org/abs/2612.05742) judged papers only as well as two or three people.
- **The short test is a toy:** at most ten minutes on your processor. It can end an idea, not confirm one.
- **Research questions only,** not products, features or names. It does best where the papers are on arXiv, and worse where they are behind paywalls or in conference proceedings.
- **Nobody has compared it with a plain prompt yet.** So that you can, every run also writes one or two drafts from a plain prompt and puts them among the others unlabelled. `~/.local/share/idea/writers.jsonl` keeps the score.

## How it is built

| Part | What it is |
|---|---|
| [SKILL.md](skill/SKILL.md) | what your chat does: understand the request, ask once, start a copy of the chat, pass on the result |
| [references/](skill/references) | what that copy follows, one file per kind of run; the criteria that ideas are scored by; what earlier runs taught |
| [workflows/](skill/workflows) | the helpers' orders and the form their answers take |
| [scripts/](skill/scripts) | the bookkeeping: the estimate, who goes on, copies of the ideas without their writers' names, the final table |

Every run takes a copy of the scripts along, so an update can't disturb a run that is under way. Helpers start their scripts through a small wrapper, which stops them at 4 GB of memory or 10 minutes and hides the graphics card.

### Self-tests

```sh
python3 ~/.claude/skills/idea/scripts/selftest.py
```

From a checkout: `python3 skill/scripts/selftest.py`. The self-tests play whole runs through with pretend helpers, including helpers that give no answer and rounds in which too few ideas survive. They need Node.js, take about half a minute, call no model, change nothing outside a temporary folder, and end with
"all passed". Until a deeper run has fetched IDEAgent, they skip the part about it. With `--ask` they also ask a model once which number in a request is the count; that uses a little of your limit.

## Sources and credits

### What came from where

| Source | What this skill took from it |
|---|---|
| **IDEAgent**: Gumma, Majumder, Sinhahajari and Poria, 2026. [Paper](https://arxiv.org/abs/2607.22375), [code](https://github.com/declare-lab/IDEAgent) (MIT, as its `pyproject.toml` says; it has no licence file) | One of the three kinds of writer in deeper runs. Its whole search runs with its own code and prompts, unedited, at commit [86ff58f](https://github.com/declare-lab/IDEAgent/commit/86ff58ff9065600f4bd81eb415a1b3565130b11b); fresh Claude Code helpers answer its model calls. Three things are set differently: drafts that pass are not rewritten, three helpers instead of five judge whether a draft is sound, and the topic goes in as the first paper, because IDEAgent never shows a model the topic's name. Its code is not in this repository; only its settings are, changed as [NOTICE](NOTICE) says. |
| **El Agente Creativo**: Zhang, Gonthier, Nakaji, Zook, Aspuru-Guzik and Bernales, 2026. [Paper](https://arxiv.org/abs/2612.21016) (CC BY 4.0) | Giving every draft to a fresh writer with a direction of its own, and the request to that writer, adapted from the paper's Table 18. [NOTICE](NOTICE) says what was changed. |
| **IdeaSpark** in ResearchStudio-Idea: Zhao and others, 2026. [Paper](https://arxiv.org/abs/2607.04439) (CC BY 4.0), [code](https://github.com/microsoft/ResearchStudio) (MIT) | Two questions for the checkers, in our words. What is the obvious version of this idea, and why does it not settle the matter? There are [three honest answers](https://github.com/microsoft/ResearchStudio/blob/2606133/ResearchStudio-Idea/skills/idea_spark/references/design-notes.md): it rests on something false, it works and is known, or it works and nobody believes it. And does the prediction test more than what was changed? |
| **ARIS**: Yang, Li and Li, 2026. [Paper](https://arxiv.org/abs/2605.03042) (CC BY 4.0), [code](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep) (MIT) | The rule that "already answered" needs a named paper, from its [novelty check](https://github.com/wanshuiyin/Auto-claude-code-research-in-sleep/blob/d2d7484/skills/novelty-check/SKILL.md), in our words. |
| **ideate**, by Mads Thines, 2026. [Code](https://github.com/mthines/agent-skills/blob/a252d3c/skills/analysis/ideate/SKILL.md) (MIT) | Saying what holds a weaker idea back, and naming one bold pick. |
| **AI Research Preference Models**: Foster and others, 2026. [Paper](https://arxiv.org/abs/2608.13940) | Why every survivor gets a short test before anybody ranks it: trials of five minutes picked the better of two machine-learning programs 79% of the time with a large graphics card and about 73% on the processor alone, as here (read off its Figure 11); single models that only read, 65 to 67%. |
| **Ideation Arena**: Chen and others, 2026. [Paper](https://arxiv.org/abs/2608.29696) | Why drafts from a plain prompt go in among the others: in a blind vote by 105 researchers, some agent systems did worse than the plain model. |
| **Aggregate vs. Personalized Judges**: Hirota and others, 2026. [Paper](https://arxiv.org/abs/2604.22517) | Why the skill remembers which ideas you kept or dropped, and why: judges that had seen a person's earlier scores agreed with that person better. |
| **The Ideation-Execution Gap**: Si, Hashimoto and Yang, 2025. [Paper](https://arxiv.org/abs/2506.20803) | Why the report warns that a score on paper is no forecast. |
| **Second Opinions or Echoes?**: Wei and others, 2026. [Paper](https://arxiv.org/abs/2612.05742) | Why the report does not count its three scorers as three opinions, and why no other model families were added. |

The scoring criteria, the order of the steps, all other requests to helpers and the scripts were written for this project.

**Services it asks.** The scripts look up the titles and abstracts of cited papers. They send paper IDs and nothing else.

- [arXiv](https://info.arxiv.org/help/api/index.html). Thank you to arXiv for use of its open access interoperability.
- [OpenAlex](https://openalex.org) (Priem, Piwowar and Orr, 2022).
- [Semantic Scholar](https://www.semanticscholar.org/product/api) (Kinney and others, 2023; second version 2025).
- The helpers search with [alphaXiv](https://www.alphaxiv.org) if you have connected it, and with Claude Code's web search.

### Looked at, but not used

| Source | What it does | Why not |
|---|---|---|
| [AI-Researcher](https://github.com/HKUDS/AI-Researcher) (Tang and others, 2025, [paper](https://arxiv.org/abs/2505.18705)) | carries research through from idea to paper | not tried yet; in Ideation Arena it was the only one of five agent systems that beat the plain model on both base models |
| [AI-Researcher](https://github.com/NoviScl/AI-Researcher) (Si, Yang and Hashimoto, 2024, [paper](https://arxiv.org/abs/2409.04109)) | searches, writes many ideas, removes repeats, ranks and filters | its first step, thousands of short ideas, was more than wanted here |
| [IdeaScientist](https://github.com/jiarui-liu/IdeaScientist) (Liu and others, 2026, [paper](https://arxiv.org/abs/2610.04074)) | looks for a mechanism in another field that solved a similar problem | a trained system of its own; its code may not be used commercially |
| [Abelio](https://arxiv.org/abs/2611.22988) (Nah and others, 2026) | restates the goal in other terms before it searches | not tried yet; its authors tested it in cell biology |
| [InsightPro](https://github.com/Einsia/InsightPro) (Liu and others, 2026, [paper](https://arxiv.org/abs/2611.40962)) | a library of insights condensed from papers | its own library and service; the repository states no licence |
| [Co-Scientist](https://arxiv.org/abs/2502.18864) (Gottweis and others, 2025) | ideas compete in a tournament | the full code is not public |
| [BVSR](https://arxiv.org/abs/2611.12184) (Xu and others, 2026) | writes from little information about the task, selects with what earlier tries showed | needs earlier results on the same task |
| [BoLeBench](https://arxiv.org/abs/2612.35887) (Yang and others, 2026) | tests how well models pick the better research attempt | counting wins between pairs picked the best attempt 2.8 points more often, too little for its price here |
| [Idea diversity in LLMs](https://arxiv.org/abs/2602.20408) (Deng, Brucks and Toubia, 2026) | has the model think as different ordinary people | writers get different starting points instead |
| [ce-ideate](https://github.com/EveryInc/compound-engineering-plugin/tree/main/skills/ce-ideate), [ADHD](https://github.com/UditAkhourii/adhd), [cc-tree](https://github.com/skymanbp/cc-tree), [av/skills ideate](https://github.com/av/skills/tree/master/ideate) (all MIT) | skills that find ideas on any subject | general; this one is for research questions, with their literature |

<details>
<summary>BibTeX for the papers used and quoted</summary>

```bibtex
@misc{gumma2026ideagentagenticqualitydiversitysearch,
      title={IDEAgent: Agentic Quality-Diversity Search for Research Idea Generation},
      author={Varun Gumma and Navonil Majumder and Soumitra Sinhahajari and Soujanya Poria},
      year={2026},
      eprint={2607.22375},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2607.22375}
}

@misc{zhang2026elagentecreativoways,
      title={El Agente Creativo: The Many Ways an Idea Begins},
      author={Zijian Zhang and Jérôme F. Gonthier and Kouhei Nakaji and Alex Zook and Alán Aspuru-Guzik and Varinia Bernales},
      year={2026},
      eprint={2612.21016},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2612.21016}
}

@misc{zhao2026researchstudioideaevidencegroundedresearchideationskill,
      title={ResearchStudio-Idea: An Evidence-Grounded Research-Ideation Skill Suite from ML Conference Outcomes},
      author={Qihao Zhao and Yangyu Huang and Yalun Dai and Lingao Xiao and Jianjun Gao and Xin Zhang and Wenshan Wu and Scarlett Li and Yang He and Yan Lu and Yap Kim Hui},
      year={2026},
      eprint={2607.04439},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2607.04439}
}

@misc{yang2026arisautonomousresearchadversarial,
      title={ARIS: Autonomous Research via Adversarial Multi-Agent Collaboration},
      author={Ruofeng Yang and Yongcan Li and Shuai Li},
      year={2026},
      eprint={2605.03042},
      archivePrefix={arXiv},
      primaryClass={cs.SE},
      url={https://arxiv.org/abs/2605.03042}
}

@misc{foster2026airesearchpreferencemodels,
      title={AI Research Preference Models},
      author={Thomas Simon Foster and Bassel Al Omari and Tingchen Fu and Thomas Mann and Carl Domond and Lucia Cipolina-Kun and Bhavul Gauri and Muna Aghamelu and Alexander D. Goldie and Eryk Helenowski and Jean-Christophe Gagnon-Audet and Alberto Pepe and Saba Nazir and Daniel Izcovich and Noam Levi and Rishi Hazra and Karen Hambardzumyan and Nicolas Baldwin and Xian Li and Martin Josifoski and Paris Giampouras and Masoud Jalili Sabet and Anya Sims and Hela Momand and Tatiana Shavrina and Despoina Magka and Jason Weston and Yulin Wang and Anirudh Goyal and João Henriques and Yoram Bachrach and Emily McMilin and Jakob Nicolaus Foerster},
      year={2026},
      eprint={2608.13940},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2608.13940}
}

@misc{chen2026ideationarenaevaluatingllm,
      title={Ideation Arena: Evaluating LLM Generated Research Ideas with Battle-style Human Expert Assessment},
      author={Zhiyu Chen and Keyu Zhao and Jigao Fu and Dong Liang and Yanbiao Wu and Jiaoyang Li and Haidong Xue and Xinhua Zeng and Yuanyi Zhen and Fengli Xu and Yong Li},
      year={2026},
      eprint={2608.29696},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2608.29696}
}

@misc{hirota2026aggregatevspersonalizedjudges,
      title={Aggregate vs. Personalized Judges in Business Idea Evaluation: Evidence from Expert Disagreement},
      author={Wataru Hirota and Tomoki Taniguchi and Tomoko Ohkuma and Kosuke Takahashi and Takahiro Omi and Kosuke Arima and Takuto Asakura and Chung-Chi Chen and Tatsuya Ishigaki},
      year={2026},
      eprint={2604.22517},
      archivePrefix={arXiv},
      primaryClass={cs.CL},
      url={https://arxiv.org/abs/2604.22517}
}

@misc{si2025ideationexecutiongapexecutionoutcomes,
      title={The Ideation-Execution Gap: Execution Outcomes of LLM-Generated versus Human Research Ideas},
      author={Chenglei Si and Tatsunori Hashimoto and Diyi Yang},
      year={2025},
      eprint={2506.20803},
      archivePrefix={arXiv},
      primaryClass={cs.CL},
      url={https://arxiv.org/abs/2506.20803}
}

@misc{wei2026secondopinionsechoesmeasuring,
      title={Second Opinions or Echoes? Measuring Shared Errors Across LLM Peer Review Stages},
      author={Yuxiang Wei and Sherry Ruan and Liwei Jiang and Qizhen Lan and Jonas Mueller},
      year={2026},
      eprint={2612.05742},
      archivePrefix={arXiv},
      primaryClass={cs.CL},
      url={https://arxiv.org/abs/2612.05742}
}

@misc{sternlicht2026oldideasnovelproblems,
      title={Old Ideas, Novel Problems: The Instability of LLM-Based Novelty Evaluation},
      author={Noy Sternlicht and Simra Shahid and Peter Jansen and Daniel S. Weld and Pao Siangliulue and Tom Hope},
      year={2026},
      eprint={2610.02022},
      archivePrefix={arXiv},
      primaryClass={cs.CL},
      url={https://arxiv.org/abs/2610.02022}
}

@misc{priem2022openalexfullyopenindexscholarly,
      title={OpenAlex: A fully-open index of scholarly works, authors, venues, institutions, and concepts},
      author={Jason Priem and Heather Piwowar and Richard Orr},
      year={2022},
      eprint={2205.01833},
      archivePrefix={arXiv},
      primaryClass={cs.DL},
      url={https://arxiv.org/abs/2205.01833}
}

@misc{kinney2025semanticscholaropendata,
      title={The Semantic Scholar Open Data Platform},
      author={Rodney Kinney and Chloe Anastasiades and Russell Authur and Iz Beltagy and Jonathan Bragg and Alexandra Buraczynski and Isabel Cachola and Stefan Candra and Yoganand Chandrasekhar and Arman Cohan and Miles Crawford and Doug Downey and Jason Dunkelberger and Oren Etzioni and Rob Evans and Sergey Feldman and Joseph Gorney and David Graham and Fangzhou Hu and Regan Huff and Daniel King and Sebastian Kohlmeier and Bailey Kuehl and Michael Langan and Daniel Lin and Haokun Liu and Kyle Lo and Jaron Lochner and Kelsey MacMillan and Tyler Murray and Chris Newell and Smita Rao and Shaurya Rohatgi and Paul Sayre and Zejiang Shen and Amanpreet Singh and Luca Soldaini and Shivashankar Subramanian and Amber Tanaka and Alex D. Wade and Linda Wagner and Lucy Lu Wang and Chris Wilhelm and Caroline Wu and Jiangjiang Yang and Angele Zamarron and Madeleine Van Zuylen and Daniel S. Weld},
      year={2025},
      eprint={2301.10140},
      archivePrefix={arXiv},
      primaryClass={cs.DL},
      url={https://arxiv.org/abs/2301.10140}
}
```

</details>

## Licence

[Apache-2.0](LICENSE), copyright 2026 Kahngjoon Koh. If you pass it on, keep [NOTICE](NOTICE) with it. To cite the skill, use [CITATION.cff](CITATION.cff) or GitHub's "Cite this repository".
