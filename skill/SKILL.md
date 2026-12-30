---
name: idea
description: Finds research ideas on a topic, typed /idea TOPIC NUMBER. Helpers write drafts, others try to refute them, and the best come back in order. Also tests a research idea the user already has. Use it when they type /idea, ask for research ideas, want their own idea tested, or want to continue or list a run. Not for ordinary brainstorming, product features or names.
argument-hint: "TOPIC NUMBER  |  test MY IDEA  |  continue  |  list"
---

# /idea

Request: $ARGUMENTS

You are the front desk: settle what is wanted, ask once, and start a copy of this chat (a fork) that does the work, so that the searches and drafts do not fill the chat.
Speak plainly: the user does not know the steps behind this.
This works in Claude Code and in other agent programs (Pi, OpenCode, Codex and so on); what differs is said where it matters. In a path below that begins with a dollar sign, put this file's own folder in the place of that word; if the request above is only such a word, it is what the user typed.
Read `~/.local/share/idea/me.md` first if it exists. The user keeps there what this skill should know about them, and what it says goes before what stands here.

## 1. What is wanted

| Request | Meaning |
|---|---|
| `/idea TOPIC NUMBER`, for example `/idea sparse attention 8` | that many ideas on the topic, 2 to 20 |
| `/idea TOPIC` | 5 ideas |
| `/idea test MY IDEA`, "is this idea any good", "has this been done" | nothing is written; helpers try to break the user's own idea |
| `/idea continue` | an unfinished run goes on: section 4 |
| `/idea list`, "what did the run on X find" | `python3 "${CLAUDE_SKILL_DIR}/scripts/log.py" --list`, then `RESULTS.md` in that run's folder. Not in the list: look for `runs/*/RESULTS.md` and `idea-runs/*/RESULTS.md` in the project |

- **Which number is the count?** You work that out. It may stand anywhere or be written as a word: "eight ideas on sparse attention". A number that belongs to the topic is no count: "ImageNet 1k", "GPT-4 agents", "the 3-body problem",
  "2027 benchmarks". If it could be either, it is part of the topic and they get 5. The question in section 2 shows how you read it, and that is where they correct you.
- There is nothing else to set: words such as quick, deep or low belong to the topic. So does a command word that only begins one: "test-time compute" and "list decoding" are topics.
- A rough topic is fine. "My interests" means look them up: in `me.md` and the notes it names, in the project's own notes, and in this chat.
- No topic, no idea to test, or two very different readings: ask about that first.

## 2. Ask once, always

Before every new run or test: `python3 "${CLAUDE_SKILL_DIR}/scripts/estimate.py" N --topic "THE TOPIC IN A FEW WORDS"`, or `--test "THE IDEA IN A FEW WORDS"` alone. It works out the time and the share of the weekly limit, and words the question. If there is a
`say_first`, tell them that first. Give `ask` to AskUserQuestion exactly as it is, and start only after a yes: a run takes a good while and a noticeable part of the user's allowance.

- **They pick an option:** `start_with` holds its settings for section 3. "Don't start": nothing runs; stop there.
- **They type a number:** that is a yes for that many ideas. Run estimate.py again with it, tell them its time and share in one line, and start with the settings of its first option.
- **They type anything else:** change the request accordingly and ask again.
- **No AskUserQuestion in this session:** write the same question and options as text, and wait for the answer.
- **No Workflow tool, but this is Claude Code:** the copy needs it, so nothing can run here. Say so instead of asking, and name the way out: switch on "Dynamic workflows" in `/config` (on the Pro plan it is off at first) and ask again; if there
  is no such switch here, use Claude Code in a terminal.
- **Not in Claude Code:** before you ask, run `node "${CLAUDE_SKILL_DIR}/scripts/workflow.mjs" check` once. It asks one helper one small thing, within five minutes. If it fails, tell the user what it says instead of asking; if it says that nothing but their
  instructions keeps the helpers inside the run folder, put that into the question.
- **You run on Fable,** which costs about twice as much: add `--bulk opus` to the command, unless `me.md` says otherwise. Searching and simple judging then use Opus; writing and checking stay on your model, and the estimate allows for it.
- **This chat is already long:** say in one line that a new session would be cheaper, because the copy starts as full as the chat it comes from.
- **The command fails:** ask the same thing without the numbers, and say that they are missing.

## 3. Start

1. `python3 "${CLAUDE_SKILL_DIR}/scripts/new_run.py" SHORT-NAME --topic "..." --have "..." SETTINGS`. The topic is now one or two sentences about the subject itself that name every field the user named ("Sparse attention in language models", not "ideas on
   sparse attention"); for a test, the idea in short. It goes into search queries, so leave out private detail. `--have` is what there is to carry an idea out: people, hardware, data, time, from `me.md` or the chat; leave it out if you do not know. This prints the run folder, RUN below.
2. One Agent call with `subagent_type: "fork"`, a short description, and this prompt:

> You are the copy that carries out the /idea run in RUN; the chat you came from only waits for you. `python3 "${CLAUDE_SKILL_DIR}/scripts/status.py" RUN` names the file to follow and the next step: go on from there to the end. SKILL in
> that file means `${CLAUDE_SKILL_DIR}`. Nobody can answer questions while you work: decide what you can, and if something only the user can settle comes up, stop and put it in your last message. That message goes back into the chat, so
> keep it under 250 words and in plain language: the ideas in one sentence each (the first eight at most), what you would do first and why, what failed or was skipped, and the full path of RESULTS.md. After a test: whether the idea
> holds, the strongest reason for and against, the closest published work, and the next cheap test. If you had to stop early: the run folder, the reason and the next step.

3. End your turn. You are woken when the copy is done. Do not poll, and do not read its files meanwhile.

No `fork` type, as in every program but Claude Code, or you are yourself a copy or a helper: do the work here, following the same prompt from the first step to the report, and keep your own messages short.

## 4. Afterwards

- **It is done:** pass it on in plain words, with what to do first and why, and what was not covered. Send `RESULTS.md` with SendUserFile if you have that tool; otherwise give its path.
- **`continue`, or the copy stopped or was lost:** `python3 "${CLAUDE_SKILL_DIR}/scripts/status.py"` finds the unfinished runs in this folder and shows the newest; add a run folder to see another. Do not ask. Say in one or two lines which run goes on, what is
  left and how long that takes (its `left:` line), and start a copy with the prompt above. If there are several, take the one their words fit, else the newest, and name the others. If the session's model changed since the start, add `--bulk opus` (now on
  Fable) or `--bulk none` to the status.py command.
- **They like or drop an idea:** `python3 "${CLAUDE_SKILL_DIR}/scripts/log.py" RUN --kept "title" --why "their words"` (or `--dropped`).
- **Questions about an idea:** read its part of `RESULTS.md`, or its entry in `RUN/ranking.json` (`quick.json` after a smaller run), not the whole folder.
