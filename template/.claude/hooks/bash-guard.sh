#!/usr/bin/env bash
# From the agentic template: change the template, not this copy.
# Bash guard: the git and shell policy of the worktree workflow. It reads the command as the shell
# does, into simple commands and their words, and checks the words of each simple command.
# Exit 0 allows the command, and exit 2 blocks it with a reason. Any other exit, or a run past the
# hook's timeout, also blocks it: the hook entry in .claude/settings.json sets onFailure to block.
# Pure bash 3.2 regex via [[ =~ ]] — NO grep (grep can be a ugrep shim, which mis-parses flags).
# -f: the guard splits command text into words, and must never expand it into file names.
set -fuo pipefail
# Bytes: the guard looks for ASCII only, and bash takes bytes apart several times faster.
LC_ALL=C

COMMAND="$(jq -r '.tool_input.command')" || exit 1

# agentic.conf is read line by line, never sourced, so the guard runs no code but its own.
HERE="$(cd "$(dirname "$0")" && pwd)"
AGENT_MERGES=false
if [ -f "$HERE/../agentic.conf" ]; then
  while IFS= read -r line || [ -n "$line" ]; do
    case "$line" in AGENT_MERGES=*) AGENT_MERGES="${line#AGENT_MERGES=}" ;; esac
  done <"$HERE/../agentic.conf"
fi

# RE_RM_ROOT and RE_PROT_REMOTE_REF read words joined, with a blank before and after each word.
RE_RM_ROOT=' -([a-zA-Z]*[rR][a-zA-Z]*f|[a-zA-Z]*f[a-zA-Z]*[rR])[a-zA-Z]* (.* )?(/|~|[$]HOME|[$][{]HOME[}])/?[*]? '
RE_PROT_REMOTE_REF=' (origin|upstream)/(main|staging|develop)[~^@ ]'
RE_PROT_BRANCH='^(develop|staging|main)$'
RE_TASK_BRANCH='^[^/]+/([0-9]+)-'
RE_SHELL_C='^-[a-zA-Z]*c[a-zA-Z]*$'
RE_NO_VERIFY='^--no-verify(=|$)'
RE_SHORT_N='^-[a-zA-Z]*n[a-zA-Z]*$'
RE_HOOK_ENV='(^| )(SKIP|HUSKY)=.'
RE_HOOKS_PATH='^(--config-env=)?core\.hooksPath'
RE_API_REST_MERGE='pulls/[^[:space:]/]+/merge([^a-zA-Z_-]|$)'
RE_API_PUT='(-X|--method)[[:space:]=]*(PUT|put)'
RE_API_GRAPHQL_MERGE='mergePullRequest|enablePullRequestAutoMerge'
RE_GH_URL='github\.com[:/]+([^/]+/[^/]+)$'
# Read on the words one per line. gh takes -R or --repo, and its value, between pr and merge too.
RE_PR_MERGE=$'\npr(\n(-R|--repo)(=|\n)?[^\n]*)*\nmerge\n'
# After a <: a here-string's <<, or a heredoc's < with an optional - and the delimiter word.
RE_HEREDOC="^(<<|<(-?)[[:blank:]]*(([^[:space:];&|()<>'\"]|'[^']*'|\"[^\"]*\")+))"

block() {
  echo "Blocked: $1" >&2
  exit 2
}

# Some files get no check but the commit hooks before CI: a skipped hook lands unchecked code.
block_hook_skip() {
  block "skipping the commit hooks. Fix what the hook reports; if a hook itself is broken, tell the user."
}

HOOK_ENV_EXPORTED=""
# A check starts after each word that ends in a program's name: the first can be SHELL=/bin/bash.
check_command() {
  local word at=0 sets_hook_env=""
  while [ $# -gt 0 ]; do
    word="$1"
    shift
    at=$((at + 1))
    [[ "$word" =~ $RE_HOOK_ENV ]] && sets_hook_env=1
    # bash 3.2's ${word##*/} costs the square of the word's length, and a PR body is one word.
    case "/$word" in
      */git) check_git "$@" ;;
      */gh) check_gh "$at" "$@" ;;
      */rm) [[ " $* " =~ $RE_RM_ROOT ]] && block "'rm -rf' targeting filesystem root or home directory." ;;
      */export) [[ " $*" =~ $RE_HOOK_ENV ]] && HOOK_ENV_EXPORTED=1 ;;
      */eval) read_text "${*//$QUOTED_NL/$NL}" none ;;
      */sh | */bash | */dash | */ksh | */zsh) check_shell "$@" ;;
    esac
  done
}

# Read what a shell can run: the line's heredocs so far, its own or piped, and the words after its -c.
check_shell() {
  local word
  heredocs_to_shell=${#heredocs[@]}
  while [ $# -gt 1 ] && ! [[ "$1" =~ $RE_SHELL_C ]]; do shift; done
  # An option, its value or a redirection can stand before the command: bash -c -o pipefail <command>.
  for word in "${@:2}"; do read_text "${word//$QUOTED_NL/$NL}" none; done
}

# Block an API merge, and a PR merge into a protected branch or in another form; $1 is gh's place.
check_gh() {
  local at="$1" words
  shift
  if [ "${1-}" = api ] && { [[ "$*" =~ $RE_API_GRAPHQL_MERGE ]] ||
    { [[ "$*" =~ $RE_API_REST_MERGE ]] && [[ "$*" =~ $RE_API_PUT ]]; }; }; then
    block "merging through the GitHub API. Use 'gh pr merge', which checks the PR's base branch."
  fi
  printf -v words '\n%s' "$@"
  [[ "$words$NL" =~ $RE_PR_MERGE ]] && merges_protected "$at" "$@" && block "$MERGE_WHY"
}

# Does this merge land a PR in a protected branch, or come in another form? MERGE_WHY says why.
merges_protected() {
  local pr strategy match="" out base head oid prrepo verdict
  if [ "$1 $# $2 $3 ${5-}" = "1 5 pr merge --merge" ] && [[ "$4" != -* ]]; then
    pr="$4" strategy=merge
  elif [ "$1 $# $2 $3 ${5-} ${6-}" = "1 7 pr merge --squash --match-head-commit" ] && [[ "$4" != -* ]]; then
    pr="$4" strategy=squash match="$7"
  else
    MERGE_WHY="merging a PR in a form the guard does not read. Merge as 'gh pr merge <pr> --merge' or 'gh pr merge <n> --squash --match-head-commit <sha>', word for word."
    return 0
  fi
  out="$(cd "$dir" 2>/dev/null && gh pr view "$pr" --json baseRefName,headRefName,headRefOid,url,statusCheckRollup \
    2>/dev/null | jq -r -L "$HERE" 'include "bash-guard"; merge_lookup' 2>/dev/null)" || out=""
  read -r base head oid prrepo verdict <<<"$out"
  if [ -z "$base" ]; then
    MERGE_WHY="merging a PR whose base branch could not be looked up; it may be develop, staging or main. Leave the merge to the owner."
    return 0
  fi
  [[ "$base" =~ $RE_PROT_BRANCH ]] || return 1
  if [ "$head>$base" = "develop>staging" ] || [ "$head>$base" = "staging>main" ]; then
    [ "$strategy" = merge ] && return 1
    MERGE_WHY="merging the promotion $head → $base as a squash. A squash gives $base commits $head never had, so the branches drift apart and the next promotion conflicts: merge it with --merge."
    return 0
  fi
  MERGE_WHY="merging a PR into '$base'. Nothing lands on develop, staging or main without the owner: leave the merge to them."
  [ "$base" != develop ] || [ "$AGENT_MERGES" != true ] || agent_merge_breaks_rule
}

# Does the agent's merge of this PR into develop break a rule? MERGE_WHY names the first it breaks.
agent_merge_breaks_rule() {
  local own
  own="$(git -C "$HERE" remote get-url origin 2>/dev/null | tr '[:upper:]' '[:lower:]')"
  own="${own%/}"
  if [[ "${own%.git}" =~ $RE_GH_URL ]]; then own="${BASH_REMATCH[1]}"; else own=""; fi
  if [ -z "$own" ] || [ "$prrepo" != "$own" ]; then
    MERGE_WHY="merging a PR of '$prrepo' into develop. This project lets the agent merge only its own repository's PRs${own:+ ($own)}: leave this merge to the owner."
  elif [ "$strategy" != squash ]; then
    MERGE_WHY="merging into develop as a merge commit: develop takes squash merges."
  elif [ "$match" != "$oid" ]; then
    MERGE_WHY="merging into develop without pinning the head the checks ran on: pass --match-head-commit $oid, the PR's head, so a later push cannot land unchecked."
  elif [ "$verdict" != "checks passed" ]; then
    MERGE_WHY="merging into develop while the checks on $oid read '$verdict', not 'checks passed'. Wait with 'gh pr checks <n> --watch', then merge."
  else
    return 1
  fi
}

# Check the git subcommand, in the folder git runs in. git reads core.hooksPath whatever its case.
check_git() {
  local gitdir="$dir" word
  shopt -s nocasematch
  for word; do [[ "$word" =~ $RE_HOOKS_PATH ]] && block_hook_skip; done
  shopt -u nocasematch
  while [[ "${1-}" == -* ]]; do
    [ "$1" = -C ] && case "${2-}" in /*) gitdir="$2" ;; *) gitdir="$gitdir/${2-}" ;; esac
    case "$1" in -C | -c | --git-dir | --work-tree | --namespace | --config-env | --attr-source) shift ;; esac
    shift
  done
  case "${1-}" in
    push) check_push "${@:2}" ;;
    commit) check_commit "${@:2}" ;;
    switch | checkout) check_switch "$@" ;;
    reset)
      [[ " $* " == *" --hard "* && " $* " =~ $RE_PROT_REMOTE_REF ]] &&
        block "'git reset --hard' against a protected remote ref. Use 'git revert' or run it manually outside Claude."
      ;;
  esac
}

# Block a push past the hooks, and a push to a protected branch of a remote that holds a branch.
check_push() {
  local word repository="" refspecs=0 writes="" branch
  branch="$(git -C "$gitdir" rev-parse --abbrev-ref HEAD 2>/dev/null)"
  while [ $# -gt 0 ]; do
    word="$1"
    shift
    [[ "$word" =~ $RE_NO_VERIFY ]] && block_hook_skip
    # A redirection's target, and the number or & of what it redirects, are no words of git's.
    if [[ "$word" == *[\<\>]* ]]; then
      [[ "$word" == *[\<\>] ]] && shift
      word="${word%%[\<\>]*}"
      [[ "$word" =~ ^[0-9]*\&?$ ]] && continue
    fi
    case "$word" in
      --all | --branches | --mirror) word='*' ;;
      -o | --push-option | --repo | --receive-pack | --exec | --recurse-submodules) shift ;;
    esac
    [[ "$word" == -* ]] && continue
    [ -z "$repository" ] && [ "$word" != '*' ] && repository="$word" && continue
    refspecs=$((refspecs + 1))
    writes_protected "$word" && writes=1
  done
  [ "$refspecs" = 0 ] && writes_protected HEAD && writes=1
  [ -n "$writes" ] && ! remote_is_empty "$repository" && block "$PUSH_WHY"
  return 0
}

# Does a push of this refspec, [+][<src>][:<dst>], write a protected branch? PUSH_WHY says how.
writes_protected() {
  local dst="${1##*:}"
  dst="${dst#+}"
  dst="${dst#refs/heads/}"
  case "$dst" in
    "" | *"*"*) PUSH_WHY="pushing every branch, the protected ones (develop/staging/main) among them. Name the branch to push." ;;
    *[\$\`]*) PUSH_WHY="pushing to '$dst', a branch the guard cannot read. Name the branch, or push the current one as HEAD." ;;
    HEAD | @) [[ "$branch" =~ $RE_PROT_BRANCH ]] && PUSH_WHY="current branch '$branch' is protected; direct push is disabled. Open a PR instead." ;;
    *) [[ "$dst" =~ $RE_PROT_BRANCH ]] && PUSH_WHY="direct push to a protected branch (develop/staging/main). Open a PR instead." ;;
  esac
}

# Does the remote $1 hold no branch? ls-remote exits 2 only when the remote answers and has none.
remote_is_empty() {
  local known
  known="$(git -C "$gitdir" for-each-ref --count=1 "refs/remotes/$1" 2>/dev/null)" || return 1
  [ -z "$known" ] || return 1
  git -C "$gitdir" ls-remote --exit-code "$1" 'refs/heads/*' >/dev/null 2>&1
  [ $? = 2 ]
}

# Block a commit past the hooks (-n is --no-verify), and a commit in a main checkout.
check_commit() {
  local word dirs newest branch
  [ -z "$sets_hook_env$HOOK_ENV_EXPORTED" ] || block_hook_skip
  for word; do [[ "$word" =~ $RE_NO_VERIFY || "$word" =~ $RE_SHORT_N ]] && block_hook_skip; done
  dirs="$(git -C "$gitdir" rev-parse --path-format=absolute --absolute-git-dir --git-common-dir 2>/dev/null)" || return 0
  [ "${dirs%%"$NL"*}" = "${dirs#*"$NL"}" ] || return 0
  # An empty repository takes its first commit in its main checkout: no branch can start a worktree.
  newest="$(git -C "$gitdir" rev-list -n 1 --all 2>/dev/null)" && [ -z "$newest" ] && return 0
  branch="$(git -C "$gitdir" rev-parse --abbrev-ref HEAD 2>/dev/null)"
  block "committing in the main checkout (branch '$branch'). Feature work belongs in a linked worktree — start the task with /task:start (.claude/rules/)."
}

# Block a switch to an existing branch, except to another <type>/<issue>-<slug> of the task's issue.
check_switch() {
  local word target="" current
  [ "$1" = checkout ] && case "${2-}" in -- | .) return 0 ;; esac
  [[ " ${*:2} " == *" -"[bcBC]" "* ]] && return 0
  for word in "${@:2}"; do [ -z "$target" ] && [[ "$word" != -* ]] && target="$word"; done
  current="$(git -C "$gitdir" rev-parse --abbrev-ref HEAD 2>/dev/null)"
  [[ "$current" =~ $RE_TASK_BRANCH ]] && [[ "$target" =~ ^[^/]+/${BASH_REMATCH[1]}- ]] && return 0
  block "switching to an existing branch is disabled in this worktree workflow. Use 'git switch -c <new>' to branch, or 'git restore' / 'git checkout -- <file>' for files. A task's worktree switches only between the branches of its own issue."
}

# Read quote by quote: a regex that pairs quotes lets one stray quote hide the commands after it.
NL=$'\n'
# A line end inside quotes, apart from the NL that ends each word of a command's text.
QUOTED_NL=$'\x1d'
TAB=$'\t'
BREAK_NONE="[\"'|;&()\`\$#< $TAB\\\\$NL]"
BREAK_DQ="[\"\`\$\\\\$NL]"
BREAK_SQ="['$NL]"
BREAK_ANSI="['\\\\$NL]"
dir=.

# Read the text $1 as commands of its own, from the state $2.
read_text() {
  local rest="$1" heredocs=() heredocs_to_shell=0
  read_commands "" "$2"
}

# Read commands off rest until the character $1 closes their nested command, from the state $2.
read_commands() {
  local close="$1" state="$2" text="" chunk ch="" before dir="$dir"
  while [ -n "$rest" ]; do
    # SC2295: BREAK_* is a bracket pattern, unquoted so it matches any one of its characters. Tried
    # quoting it, the rule's fix, but then it matches only its own text.
    # shellcheck disable=SC2295
    case "$state" in
      none) chunk="${rest%%$BREAK_NONE*}" ;;
      dq | body) chunk="${rest%%$BREAK_DQ*}" ;;
      sq) chunk="${rest%%$BREAK_SQ*}" ;;
      ansi) chunk="${rest%%$BREAK_ANSI*}" ;;
    esac
    before="$ch"
    ch="${rest:${#chunk}:1}"
    rest="${rest:${#chunk}+1}"
    text+="$chunk"
    case "$state$ch" in
      # Each word ends in NL as it is read: bash 3.2's ${text//} costs the text's length per match.
      none" " | none"$TAB") text+="$NL" ;;
      none"$NL")
        end_command
        read_heredocs
        ;;
      *"$NL") text+="$QUOTED_NL" ;;
      none\') state=sq ;;
      none\") state=dq ;;
      sq\' | dq\" | ansi\') state=none ;;
      *\\)
        [ "${rest:0:1}" = "$NL" ] || text+="${rest:0:1}"
        rest="${rest:1}"
        ;;
      none"$close")
        end_command
        return 0
        ;;
      none\; | none\| | none\)) end_command ;;
      none\&)
        # A & next to < or >, as in 2>&1 or &>file, belongs to a redirection.
        if [[ "$text" == *[\<\>] || "${rest:0:1}" == ">" ]]; then text+="&"; else end_command; fi
        ;;
      none\#)
        # A # that starts a word starts a comment, up to its line's end.
        [[ -n "$chunk" || "$before" == [\'\"\\\$\`] ]] && text+="#" && continue
        chunk="${rest%%"$NL"*}"
        rest="${rest:${#chunk}}"
        ;;
      none\<)
        text+="<"
        [[ "$rest" =~ $RE_HEREDOC ]] || continue
        text+="${BASH_REMATCH[0]}"
        rest="${rest:${#BASH_REMATCH[0]}}"
        [ -z "${BASH_REMATCH[3]}" ] || heredocs+=("${BASH_REMATCH[2]:-.}${BASH_REMATCH[3]}")
        ;;
      none\() read_commands ")" none ;;
      *\`)
        # A $ marks the nested command's output as a word the guard cannot read.
        text+='$'
        read_commands "\`" none
        ;;
      *\$)
        text+='$'
        case "$state${rest:0:1}" in
          *\() rest="${rest:1}" && read_commands ")" none ;;
          none\') rest="${rest:1}" && state=ansi ;;
        esac
        ;;
    esac
  done
  end_command
}

# Split the command's text into its words, check them, and start the next command.
end_command() {
  local words=()
  IFS="$NL" read -r -d '' -a words <<<"$text"
  text=""
  [ "${words[0]-}" = cd ] && case "${words[1]-}" in /*) dir="${words[1]}" ;; *) dir="$dir/${words[1]-}" ;; esac
  check_command ${words[@]+"${words[@]}"}
}

# Take the body of each heredoc on the line, up to its delimiter's line; <<- strips leading tabs.
read_heredocs() {
  local heredoc delim lines body taken=0
  for heredoc in ${heredocs[@]+"${heredocs[@]}"}; do
    taken=$((taken + 1))
    delim="${heredoc:1}"
    delim="${delim//[\'\"\\]/}"
    lines="$NL$rest$NL"
    while [ "${heredoc:0:1}" = - ] && [[ "$lines" == *"$NL$TAB"* ]]; do lines="${lines//"$NL$TAB"/$NL}"; done
    body="${lines%%"$NL$delim$NL"*}"
    rest="${lines:${#body}+${#delim}+2}"
    rest="${rest%"$NL"}"
    # A body is commands to a shell, or when no line ends it; a quoted delimiter makes it data.
    if [ "$taken" -le "$heredocs_to_shell" ] || [ "$body" = "$lines" ]; then
      read_text "$body" none
    elif [ "$delim" = "${heredoc:1}" ]; then
      read_text "$body" body
    fi
  done
  heredocs=()
  heredocs_to_shell=0
}

read_text "$COMMAND" none
exit 0
