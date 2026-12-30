# /idea

A skill for [Claude Code](https://code.claude.com/docs/en/skills) and [other agent programs](#other-agent-programs) that finds research ideas on a topic. Some helpers (separate agents) write short drafts, others try to knock each one down, and you get the few that are left: best first, each with the closest published work and a cheap first test. It can also try to knock down an idea of your own.

```
/idea sparse attention 5
```

It asks once before anything runs, and says how long it will take and [how much of your weekly limit](#time-and-cost) it will use. Then it works in the background while Claude Code stays open, and ends with a short answer in your chat and a report, `RESULTS.md`.

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/kahngjoonkoh/idea-skill/main/install.sh | sh
```

You need:

- **Claude Code 2.1.232 or later**, with a paid plan or an API key. On the Pro plan, first turn on "Dynamic workflows" in `/config`. Or [another agent program](#other-agent-programs) and Node.js 18 or later.
- **Python 3.10 or later**, as `python3`.
- **Linux.** macOS and WSL are untested, and on macOS nothing limits the memory of the helpers' test scripts.
- Optional: [alphaXiv](https://www.alphaxiv.org/docs/mcp), for a better paper search.

The same line updates it later. It goes to `~/.claude/skills/idea`, and to `~/.agents/skills/idea` if one of the other programs is there. What was in such a folder before is kept in `skills-retired` beside `skills`.

**Permissions.** The helpers search the web and run small Python scripts that they write. They are told to change nothing outside the run's folder, but only the permissions you give Claude Code enforce that. In manual mode a run often stops to wait for your OK. In [auto mode](https://code.claude.com/docs/en/permission-modes) that usually happens once, the first time you ever start a workflow.

**If you are an agent installing this for someone,** don't start a run to try it out: it uses part of your user's weekly limit. `python3 ~/.claude/skills/idea/scripts/selftest.py` tests it without calling a model, on Linux with systemd and Node.js.

## Commands

| You type | What happens |
|---|---|
| `/idea TOPIC` | 5 ideas |
| `/idea TOPIC 8` | 8 ideas, or any number from 2 to 20 |
| `/idea test MY IDEA` | two helpers, one after the other, try to knock down your own idea |
| `/idea continue` | an unfinished run in this project goes on, for example after a restart |
| `/idea list` | your finished runs |

## Other agent programs

Outside Claude Code, a script of the skill (`workflow.mjs`) starts the helpers: each one is a fresh, separate run of the program you are in.

| Program | State | You type | What keeps helpers in the run's folder |
|---|---|---|---|
| Pi | helpers tested | `/skill:idea TOPIC 8` | bubblewrap, if installed |
| OpenCode | helpers tested | ask for the idea skill | bubblewrap, if installed |
| Codex | written from its documentation, never run | `$idea TOPIC 8` | its own sandbox |
| Gemini CLI, Copilot CLI | written from their documentation, never run | ask for the idea skill | bubblewrap, if installed |
| any other | your own command | however it calls skills | nothing |

- **Without a sandbox, only instructions hold the helpers back.** Those that search or test read web pages and run commands without asking you; in Pi and OpenCode, those that only write or judge get no shell. With [bubblewrap](https://github.com/containers/bubblewrap) (Linux) they can still read your files (not `~/.ssh` and other key folders) and see the environment variables of your session, but write files only in the run's folder, temporary folders and the program's data. The network and services on your computer stay open to them, apart from Docker.
- **Before the first question** the skill asks one helper one small thing, and tells you if that fails. If the program runs its shell in a sandbox, it has to allow the skill's commands outside it.
- **OpenCode** keeps an archived session for every helper.
- **No weekly limit is shown,** only a rough number of tokens. The figures were measured with Claude, and a small or local model may take much longer and judge worse.
- **It works in your chat,** which stays busy until the report is there.

Lines in `~/.local/share/idea/me.md` that set this up, all optional:

```markdown
Helpers at once: 2
Helper model: provider/name
Helper command: my-agent --print
```

Four helpers work side by side if you say nothing; choose fewer for a model on your own graphics card. `Helper command` is for a program that is not in the table: it gets a request on stdin and prints the answer.

## How it works

For 5 ideas, 25 helpers take part:

1. Two look around for what is new and what is disputed, and one hands out different places to start.
2. Ten write one draft each, without seeing the others.
3. Four look for the paper that already answers a draft, or for its fatal flaw, and one puts the survivors in order.
4. Four others check the best seven again, run a short test on your processor and repair the text.
5. Three rank what is left without knowing who wrote what. The agent you talk to then settles the order.

If too few survive, one more round of drafts follows, which the estimate does not include. After that you get what is left, and it says so.

When it asks, you can also choose a smaller run, with half as many ideas and only steps 1 to 3, or a deeper one, which searches and checks more and adds drafts by [IDEAgent](#credits). The first deeper run downloads IDEAgent and its Python packages (420 to 570 MB on disk) and needs git, and uv or Python's venv module.

## Time and cost

| Run | Time | Ultra | Max | Pro |
|---|---|---|---|---|
| 2 ideas | 30 to 60 minutes | about 0.5% | about 1% | 4 to 7% |
| 5 ideas | 40 to 70 minutes | about 0.8% | 1 to 2.5% | 6 to 12% |
| 5 ideas, deeper | 2.5 to 3.5 hours | 2 to 4% | 4 to 8% | 20 to 40% |
| 3 ideas, smaller | 20 to 35 minutes | about 0.3% | about 0.6% | 2 to 5% |
| 20 ideas | 1 to 2 hours | 2 to 4% | 3 to 7% | 15 to 35% |
| a test of your own idea | 20 to 50 minutes | about 0.2% | about 0.4% | 1.5 to 3% |

The percentages are of a plan's weekly limit, if your session runs on Opus; Fable takes about double. Ultra was called Max 20x before. There are no figures for Team and Enterprise. Paying per token, 5 ideas cost about as much as 5 to 6 million input tokens.

**These are estimates,** and for Max and Pro they are scaled from Ultra. Only one run of this version has been timed: 2 ideas took 27 minutes. After your first runs, the estimate goes by those. [lessons.md](skill/references/lessons.md) has the numbers.

If a run hits your five-hour limit, it usually goes on by itself after the reset if Claude Code stays open in a terminal or the desktop app.

## What it can't do

- **It can't prove that an idea is new.** It can only say what it did not find, and language models are [shaky judges of novelty](https://arxiv.org/abs/2610.02022).
- **Its order is an opinion, not a forecast.** When researchers [carried out ideas](https://arxiv.org/abs/2506.20803), the AI-written ones fell further below their scores on paper than the human ones.
- **Its helpers share blind spots,** because they are all the same model.
- **The short test is a toy:** at most ten minutes. It can end an idea, not confirm one.
- **It is for research questions only,** and does best where the papers are on arXiv.
- **Nobody has compared it with a plain prompt yet.**

## About you

To tell the skill about yourself, write `~/.local/share/idea/me.md` in your own words (make the folder if it is missing):

```markdown
Interests: how animals find their way; cheap sensors
What I have: two people, weekends; a laptop; public data
Notes: ~/notes/ideas.md lists the ideas I already have.
Rules for helpers: never touch ~/photos
```

Helpers are told to skip your CLAUDE.md. What they must know goes after `Rules for helpers:`, all on that one line. Every helper that searches or runs code of its own is told it.

## Your data

Everything is saved on your computer: each run, with the time, tokens and share of the week it took, in the project's `idea-runs/` folder (or in `runs/`, if there is one), where git ignores it, and your list of runs and what you said about ideas in `~/.local/share/idea/`.

Nothing is sent to the author. What does leave your computer: what any session of your agent program sends to its model, the helpers' searches about your topic or idea (on the web, and at alphaXiv if you connected it), and the words and paper IDs that it looks up at arXiv, OpenAlex and Semantic Scholar.

## Uninstall

```sh
curl -fsSL https://raw.githubusercontent.com/kahngjoonkoh/idea-skill/main/install.sh | sh -s -- --uninstall
```

This removes the skill with any changes you made to it, its older versions, its helper type in `~/.claude/agents`, and IDEAgent if a deeper run fetched it. Your runs and `~/.local/share/idea/` stay until you delete them; `INDEX.md` in there lists the folder of each finished run. IDEAgent's packages stay in the cache of uv or pip; `uv cache clean` or `pip cache purge` empties it, for all your projects.

## Credits

- [IDEAgent](https://arxiv.org/abs/2607.22375) (Gumma and others, 2026; code MIT) writes part of the drafts in deeper runs, with its own code and prompts.
- [El Agente Creativo](https://arxiv.org/abs/2612.21016) (Zhang and others, 2026; CC BY 4.0): fresh writers who each get a direction of their own, and the request to them, adapted as [NOTICE](NOTICE) says.

[SOURCES.md](SOURCES.md) lists everything else that was used or looked at, with the BibTeX. Thank you to arXiv for use of its open access interoperability.

## Licence

[Apache-2.0](LICENSE), copyright 2026 Kahngjoon Koh. If you pass it on, keep [NOTICE](NOTICE) with it. To cite the skill, use [CITATION.cff](CITATION.cff).
