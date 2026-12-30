from dataclasses import dataclass
from typing import override

SAY_IT_IN_CODE = (
    "Remove the whole text. Say it with a name, a type, a smaller function or a test, and leave the"
    " rest out. Only a fact that a later session needs and that no code can show, such as how a"
    " provider behaves, goes in a rule file: the project's own one for that topic in"
    " .claude/rules/, or a new one."
)


@dataclass(frozen=True)
class Rule:
    name: str
    how_to_fix: str


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    rule: Rule
    code: str
    hint: str

    @override
    def __str__(self) -> str:
        place = f"{self.path}:{self.line}: {self.rule.name}: {self.code}"
        return f"{place}\n    {self.hint}" if self.hint else place
