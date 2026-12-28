# From the agentic template: change the template, not this copy.
# The jq programs of guard.sh: what one edit changes, which branch.sh reads too, and the answer to
# Claude Code.
# Whole-file set difference on trimmed lines, not a diff: a line that only moves or changes
# indentation is neither added nor removed, so refactoring old code never re-judges it.

def lines: split("\n");

# The file as the edit will leave it. $old_file is the content on disk ("" for a new file).
def new_file($old_file):
  .tool_input as $t
  | if ($t.content | type) == "string" then $t.content
    elif ($t.old_string // "") == "" then $t.new_string // ""
    else $old_file | split($t.old_string) | join($t.new_string // "")
    end;

def line_set: reduce .[] as $line ({}; .[$line] = true);

def trimmed: sub("^\\s+"; "") | sub("\\s+$"; "");

def edit_context($old_file; $rel):
  ($old_file | lines) as $old
  | (new_file($old_file) | lines) as $new
  | ($old | map(trimmed) | line_set) as $old_set
  | ($new | map(trimmed) | line_set) as $new_set
  | {
      rel: $rel, old: $old, new: $new,
      added: [range(0; $new | length) as $i | select($old_set[$new[$i] | trimmed] | not)
              | {line: $new[$i], at: $i}],
      removed: [$old[] | select(trimmed as $line | $new_set[$line] | not)]
    };

# The findings arrive as an array of {level, text}.
def answer:
  (map(select(.level == "stop") | .text) | join("\n\n")) as $stop
  | (map(select(.level == "remind") | .text) | join("\n")) as $remind
  | if $stop != "" then
      {hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: $stop}}
    elif $remind != "" then {hookSpecificOutput: {hookEventName: "PreToolUse", additionalContext: $remind}}
    else empty end;
