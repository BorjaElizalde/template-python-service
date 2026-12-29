# From the agentic template: change the template, not this copy.
# The jq programs of bash-guard.sh, one def each.
import "pr-checks" as checks;

# One PR lookup answers every merge question: "<base> <head> <head sha> <owner/name> <verdict>".
# The verdict goes last, since its words hold spaces.
def merge_lookup:
  [.baseRefName, .headRefName, .headRefOid,
    (.url | capture("github\\.com/(?<r>[^/]+/[^/]+)/pull/").r | ascii_downcase), checks::verdict]
  | join(" ");
