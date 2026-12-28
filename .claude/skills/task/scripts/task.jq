# From the agentic template: change the template, not this copy.
# The jq programs of task.sh, each a def named after the function or the command that runs it.
import "pr-checks" as checks {search: "../../../hooks"};

def blockers: [.blockedBy.nodes[] | select(.state == "OPEN") | "#\(.number)"] | select(. != []) | join(", ");

def parked: select(any(.labels[]; .name == "backlog"))
  | [.comments[].body | select(startswith("Parked:")) | sub("^Parked: *"; "")] | last // "no reason given";

def parent($label):
  select($label != "" and all(.labels[]; .name != $label) and .subIssuesSummary.total > 0)
  | "a parent: start its sub-issues";

def holds: "blocked by " + blockers, "parked: " + parked;

def issue_holds($label):
  "issue \(.number) is " + (parent($label), holds);

def task_hold: [holds] | select(. != []) | join("; ");

# A sub-issue of a listed issue is a piece of that issue's stack, which the issue's task builds.
def backlog_lines($tasks):
  map(.number) as $listed
  | [sort_by(.number)[] | select(.number | IN($tasks[]) | not) | select(.parent.number | IN($listed[]) | not)
    | [parked] as $parked | ($parked + ["blocked by " + blockers]) as $holds
    | {heading: (if $parked != [] then "Parked" elif $holds != [] then "Blocked" else "Ready" end),
      line: (["#\(.number) \(.title)", ($holds | select(. != []) | join("; "))] | join(": "))}]
  | ("Ready", "Blocked", "Parked") as $heading | map(select(.heading == $heading) | .line)
  | select(. != []) | "\($heading):", .[];

# $other joined in the way Claude Code joins its settings files.
def merge($other): reduce ($other | to_entries[]) as {key: $key, value: $value} (.;
  .[$key] |= if type == "object" then merge($value) elif type == "array" then . + $value else $value end);

def pr_line:
  if length == 0 then "no PR" else .[0]
  | "PR #\(.number) \(if .state == "OPEN" and .isDraft then "draft" else .state | ascii_downcase end), \(checks::verdict)"
  end;

# Sessions share the owner's login but start each comment with "## ". A comment on a line comes as a review.
def reply_due:
  .author.login as $owner
  | "## Reply to the owner up to " as $heading
  | [.comments[], .reviews[] | select(.author.login == $owner) | {body, time: (.createdAt // .submittedAt)}]
  | (map(.body | capture("^\($heading)(?<time>\\S+)").time) | max) as $answered
  | (map(select(.body | startswith("## ") | not) | .time) | max) as $asked
  | if $asked > $answered then $heading + $asked else null end;

# While $hold keeps the PR from merging, it may lack develop's newest commits.
def pr_outcome($hold):
  if .state != "OPEN" then .state | ascii_downcase
  elif reply_due then reply_due
  elif $hold == "" then checks::verdict
  elif del(.statusCheckRollup[]? | select(checks::up_to_date)) | checks::verdict == "checks failed" then "checks failed"
  else "on hold" end;

# The marks, in the order the bar and the table list them: a PR ready for the owner to merge, a
# session that waits for the owner's answer, a task stalled, whose next move is the main session's,
# a task running, and a task on hold until what its issue waits for is over.
def rank: {"🟢": 0, "💬": 1, "🛑": 2, "⏳": 3, "💤": 4}[.mark];
def legend: "🟢 PR ready to merge · 💬 your answer · 🛑 stalled · ⏳ running · 💤 on hold";

def tasks: sort_by(rank, .issue);
def need: map(select(.mark | IN("⏳", "💤") | not)) | length;
def running: map(select(.mark == "⏳")) | length;
def number_with(one; many): "\(.) \(if . == 1 then one else many end)";

def bar:
  tasks | [group_by(rank)[] | "\(.[0].mark) \(map(.name) | join(", "))"]
    + ["\(need | number_with("needs"; "need")) you"]
  | join(" · ");

def pad($width): . + " " * ($width - length);
def cell: pad(8);
def table: (map(.name | length) | max + 2) as $names
  | map(.label = (.name | pad($names)) + .title) | (map(.label | length) | max + 3) as $width
  | " " * $width + (["plan", "build", "review", "merge"] | map(cell) | join("") | sub(" +$"; "")),
    (.[] | (.label | pad($width)) + ("✓" | cell) * .steps + .mark);

def reply:
  tasks | need as $need
  | if $need == 0 then "Nothing needs you. \(running | number_with("task is"; "tasks are")) running."
    else "\($need | number_with("thing needs"; "things need")) you." end,
    (select(. != []) | "", table, "", legend);
