# Runs made before version 1.0

For the copy that goes on with one. The run brought its own kit, and it is continued with that kit: `save.py`, `collect.py`, `blind.py`, `table.py`, `papers.py`, `log.py` and the workflows in `RUN/kit/`. Two things come from SKILL instead:

- **`python3 SKILL/scripts/status.py RUN`** says what is done and what comes next. Use it wherever the instructions say `RUN/kit/status.py`.
- **The limits for scripts.** The old kit has none. Pass the `common args` that status.py prints with every workflow call: the `rules` in them make the helpers start every script with
  `bash SKILL/scripts/limited.sh`. Do the same with your own scripts.

Then, by the kind that status.py names:

- **normal, deep:** `SKILL/references/deeper.md`, from the step that comes next. These runs have no number of ideas that the user asked for: put every strong idea into the report's main part, and the good but smaller ones in two sentences each.
- **test:** `SKILL/references/test.md`, from the step that comes next.
- **quick:** 1. If it is missing, write `RUN/quick-input.json`: `{"topic": "one or two sentences", "directions": ["area: where to start", ...]}`, one direction per idea, no private detail. 2. `Workflow({scriptPath: "RUN/kit/quick.js", args: {...common, topic,
  directions}})`, save as `quick`. 3. Write the report from `RUN/quick.json`: `results` holds each idea as it stands after its check, `ranking` the order, `unchecked` the ideas whose checker failed. Say that each idea had one quick check, so these are leads.

`SKILL/references/common.md` has the rules, the report and how to close a run; they hold here too.
