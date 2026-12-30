#!/bin/sh
# Installs, updates or removes the /idea skill for Claude Code and other agent programs. It asks nothing and needs no sudo.
#
#   curl -fsSL https://raw.githubusercontent.com/kahngjoonkoh/idea-skill/main/install.sh | sh
#   curl -fsSL https://raw.githubusercontent.com/kahngjoonkoh/idea-skill/main/install.sh | sh -s -- --uninstall
#
# The first line installs the newest version or updates to it. Run as ./install.sh from a checkout, it installs that checkout instead.
# For Claude Code the skill goes to ~/.claude/skills/idea, or to $CLAUDE_CONFIG_DIR/skills/idea if that is set. If pi, opencode, codex, gemini or copilot
# is on this computer, it goes to ~/.agents/skills/idea too, which they all read. `--for claude` or `--for agents` picks one place. A skill of that name that is there
# already is moved to skills-retired/idea-DATE beside the skills folder; nothing is deleted.
#
# The second line removes what this script and the skill have put on this computer, and only that; see uninstall() below.
set -eu

REPO=${IDEA_SKILL_REPO:-https://github.com/kahngjoonkoh/idea-skill}
BRANCH=${IDEA_SKILL_BRANCH:-main}
TARBALL=${IDEA_SKILL_TARBALL:-$REPO/archive/refs/heads/$BRANCH.tar.gz}
OLDEST=2.1.232 # the first Claude Code in which a skill can hand its work to a copy of the chat without a setting

say() { printf 'idea: %s\n' "$*"; }
die() { printf 'idea: %s\n' "$*" >&2; exit 1; }

main() {
  [ -n "${HOME:-}" ] || die "HOME is not set, so your folders can't be found; nothing has changed"
  claude=${CLAUDE_CONFIG_DIR:-$HOME/.claude}
  shared=$HOME/.agents
  others=''
  for program in pi opencode codex gemini copilot; do
    command -v "$program" >/dev/null && others="$others $program"
  done
  case $* in
    '') if [ -z "$others" ]; then install claude; elif command -v claude >/dev/null || [ -d "$claude" ]; then install claude agents; else install agents; fi ;;
    '--for claude') install claude ;;
    '--for agents') install agents ;;
    --uninstall) uninstall ;;
    *) die "unknown option: $*. Without one this installs or updates the skill; --for claude or --for agents picks one place; --uninstall removes it" ;;
  esac
}

place() { # sets the folders for claude or agents
  if [ "$1" = claude ]; then config=$claude; else config=$shared; fi
  target=$config/skills/idea
  retired=$config/skills-retired
}

install() {
  target='' tmp='' new='' old=''
  trap tidy EXIT
  trap 'exit 1' HUP INT PIPE TERM # dash runs the line above only after an exit, not after a Ctrl-C

  command -v python3 >/dev/null || die "needs Python 3.10 or later, as python3"
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || die "needs Python 3.10 or later; python3 here is $(python3 -c 'import platform; print(platform.python_version())')"

  here=$(dirname "$0")
  if [ "$(basename "$0")" = install.sh ] && [ -f "$here/skill/SKILL.md" ]; then
    repo=$(cd "$here" && pwd)
  else
    for tool in curl tar gzip; do
      command -v "$tool" >/dev/null || die "needs $tool to download the skill"
    done
    tmp=$(mktemp -d)
    say "downloading $TARBALL"
    curl -fsSL "$TARBALL" -o "$tmp/skill.tar.gz" || die "couldn't download it; nothing has changed"
    repo=$tmp/repo
    mkdir "$repo"
    tar -xzf "$tmp/skill.tar.gz" -C "$repo" --strip-components=1 || die "the download is damaged; nothing has changed"
  fi
  for part in skill/SKILL.md LICENSE NOTICE; do
    [ -f "$repo/$part" ] || die "$part is missing from what was to be installed; nothing has changed"
  done

  for where in "$@"; do
    place "$where"
    put
    new='' old=''
  done

  case " $* " in *' claude '*) about_claude ;; esac
  case " $* " in *' agents '*)
    command -v node >/dev/null || say "outside Claude Code the skill needs Node.js 18 or later, and there is no node command here"
    say "in ${others:- other agent programs}: /skill:idea sparse attention (pi), \$idea sparse attention (Codex), or ask for research ideas on a topic" ;;
  esac
  say "it asks once before anything runs"
}

put() {
  if [ ! -L "$target" ] && same; then
    say "$target is already this version"
  else
    mkdir -p "$config/skills"
    new=$config/.idea-new.$$ # copied first and then moved into place, so that no session sees half a skill
    rm -rf "$new" # a killed install may have left one, and cp would copy into it
    cp -R "$repo/skill" "$new"
    cp "$repo/LICENSE" "$repo/NOTICE" "$new/" # so that whoever passes the installed folder on has them; ours() goes by NOTICE too
    find "$new" -name __pycache__ -prune -exec rm -rf {} +
    if [ -e "$target" ] || [ -L "$target" ]; then
      old=$retired/idea-$(date +%Y-%m-%d)
      n=1
      while [ -e "$old" ] || [ -L "$old" ]; do
        n=$((n + 1))
        old=$retired/idea-$(date +%Y-%m-%d)-$n
      done
      mkdir -p "$retired"
      mv "$target" "$old"
    fi
    mv "$new" "$target" || { rm -rf "$target"; die "couldn't put it in place; nothing has changed"; } # tidy() puts the old one back
    [ -z "$old" ] || say "moved the skill that was there to $old"
    say "installed in $target"
  fi
}

about_claude() {
  if command -v claude >/dev/null; then
    version=$(claude --version 2>/dev/null | sed -n 's/^\([0-9][0-9.]*\).*/\1/p')
    if [ -n "$version" ] && python3 -c 'import sys; a, b = (tuple(int(x) for x in v.strip(".").split(".")) for v in sys.argv[1:]); sys.exit(a >= b)' "$version" "$OLDEST"; then
      say "Claude Code here is $version; the skill needs $OLDEST or later (claude update)"
    fi
  else
    say "the claude command isn't here yet; the skill needs Claude Code $OLDEST or later"
  fi
  say "to try it, open Claude Code in a project folder and type:  /idea sparse attention"
  say "if /idea isn't there, type /reload-skills first"
}

tidy() { # nothing half-made stays, and the old skill goes back if the new one did not get into its place
  [ -z "$old" ] || [ -e "$target" ] || [ -L "$target" ] || mv "$old" "$target"
  rm -rf ${tmp:+"$tmp"} ${new:+"$new"}
}

same() {
  { diff -r -x __pycache__ -x LICENSE -x NOTICE "$repo/skill" "$target" && diff "$repo/LICENSE" "$target/LICENSE" && diff "$repo/NOTICE" "$target/NOTICE"; } >/dev/null 2>&1
}

# Every rm below names one thing that was found to be ours first. The list of runs, me.md and the runs themselves are the user's and stay.
uninstall() {
  found=''
  for where in claude agents; do
    place "$where"
    take_away
  done
  if grep -q 'for the /idea skill' "$claude/agents/idea-helper.md" 2>/dev/null; then # the first run adds it, see new_run.py
    remove "$claude/agents/idea-helper.md"
  fi
  agent=$HOME/.local/share/ideagent
  mark=$agent/.git/made-by-idea-skill # the first deeper run fetches IDEAgent and leaves this mark: "unfinished", then "complete"
  if [ -f "$mark" ] && [ ! -L "$agent" ]; then
    more=$(git -C "$agent" status --porcelain --untracked-files=normal --ignored 2>&1 | grep -v -e '^!! \.venv/$' -e '^!! .*__pycache__/$' || :)
    more=$more$(git -C "$agent" for-each-ref 2>&1)$(git -C "$agent" rev-list --skip=1 --max-count=1 HEAD 2>&1) || : # the skill's copy has one commit and no branch; more than that, or a stash, is the user's work
    if [ -z "$more" ] || grep -q unfinished "$mark"; then
      remove "$agent"
      say "the Python packages downloaded for it are still in the cache of uv or pip; the README says how to remove them"
    else
      say "left alone: $agent holds changes or files that the skill did not make"
    fi
  fi
  [ "$found" ] || say "nothing of the skill is installed in $claude or $shared"
  if [ -d "$HOME/.local/share/idea" ]; then
    say "kept: $HOME/.local/share/idea with your list of runs, what you said about ideas, and your me.md if you wrote one"
  fi
  say "the runs are in the projects where you started them, in idea-runs/ or runs/; they stay too"
}

take_away() {
  for skill in "$target" "$retired"/idea-[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*; do # the skill, and the old versions that updates moved away
    if ours "$skill"; then
      remove "$skill"
    elif [ -e "$skill" ] || [ -L "$skill" ]; then
      say "left alone: $skill is another skill$([ "$skill" = "$target" ] || echo "; to use it again, move it to $target")"
    fi
  done
  rmdir "$retired" 2>/dev/null || : # only if nothing is left in it
}

ours() { [ "$(head -n 1 "$1/NOTICE" 2>/dev/null)" = idea-skill ] && [ ! -e "$1/.git" ]; } # an installed copy always has this file, another skill of that name does not

remove() {
  rm -rf "$1"
  found=yes
  say "removed $1"
}

main "$@"
