# From the agentic template: change the template, not this copy.
# The verdict on a PR's checks. A pending check may be the gate, so it outweighs a gate not run.

# Each check by its newest run, as in `gh pr checks`: the head keeps the checks of every run.
def newest_runs:
  [.statusCheckRollup // [] | group_by([.workflowName, .name, .context])[] | max_by(.startedAt)];

# The check the rulesets require; the Gate workflow's read-draft passes on a draft too.
def gate: .workflowName == "Gate" and .name == "gate";

# A new run of the Gate workflow cancels the one before it: that says nothing of the code.
def cancelled_gate: .workflowName == "Gate" and .conclusion == "CANCELLED";

# This check is a status when a push to develop sets it, and a check run when the PR's own run does.
def up_to_date: (.name // .context) == "up-to-date";

def conclusion:
  if .__typename == "StatusContext" then .state
  elif .status == "COMPLETED" then .conclusion else "PENDING" end;

def passed_or_unfinished: conclusion | IN("SUCCESS", "NEUTRAL", "SKIPPED", "PENDING", "EXPECTED");

def verdict:
  newest_runs as $checks
  | if $checks == [] then "no checks"
    elif any($checks[]; (passed_or_unfinished or cancelled_gate) | not) then "checks failed"
    elif any($checks[] | conclusion; IN("PENDING", "EXPECTED")) then "checks pending"
    elif any($checks[]; gate and conclusion == "SUCCESS") then "checks passed"
    else "gate not run" end;
