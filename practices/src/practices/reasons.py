import re

from practices.findings import Rule

SKIPPED_CHECK = Rule(
    "skipped-check",
    (
        "This may switch off a check without a reason in the required form (Skipped checks in"
        " .claude/rules/). First find out whether the skip is really the only way. Read the current"
        " documentation: the rule's page in the tool's docs (ruff, basedpyright, bandit, pytest,"
        " jscpd) and the docs of any library involved; a newer version often adds a setting, an"
        " idiom or a typed API that makes the skip unnecessary. Then look for a cleaner approach:"
        " fix the code so the check passes, narrow the construct, restructure, or use the idiom"
        " the rule's docs give as its fix. If one works, use it and drop the skip.\n"
        "Keep the skip only if no approach leaves the project easier to maintain. Its reason then"
        " says why this is the most maintainable option and why each alternative was discarded, in"
        " this form: <why this is right here>. Tried <alternative>, but <why it was discarded>."
        ' Write one "Tried ..., but ..." sentence per alternative, the rule\'s documented fix among'
        " them. Only this form is checked here; review judges whether the reason holds.\n"
        "In code, the reason goes after the directive and its rule code, or on the comment lines"
        " directly above. `# fmt: off` and `# pyright:` file directives must stand alone, so their"
        " reason always goes above. In a config file, it goes on the entry's line or on the comment"
        " lines directly above it, and starts with the rule code where there is one (`# E402:"
        " ...`)."
    ),
)


def has_reason_form(text: str) -> bool:
    why, *alternatives = re.split(r"(?:^|[.#\n])\s*tried\s", text, flags=re.IGNORECASE)
    says_why = re.search("[a-z]", why, re.IGNORECASE) is not None
    discarded = [re.search(r"\bbut\s+\S", tried, re.IGNORECASE) for tried in alternatives]
    return says_why and bool(discarded) and all(discarded)
