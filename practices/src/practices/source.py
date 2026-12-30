import ast
import io
import re
import tokenize
from dataclasses import dataclass

from practices.findings import Finding, Rule

DIRECTIVE = re.compile(
    r"#\s*((fmt|type|pyright|ruff|jscpd):|(noqa|nosec|pragma|gitleaks:allow)\b)|#!", re.IGNORECASE
)
QUOTED = re.compile(r"\"(\\.|[^\"\\])*\"|'(\\.|[^'\\])*'")


@dataclass(frozen=True)
class Source:
    path: str
    lines: list[str]
    comments: dict[int, str]

    def finding(self, line: int, rule: Rule, hint: str = "") -> Finding:
        return Finding(self.path, line, rule, self.lines[line - 1].strip(), hint)

    def without_comment(self, line: int) -> str:
        return self.lines[line - 1].rstrip().removesuffix(self.comments.get(line, ""))

    def is_comment_line(self, line: int) -> bool:
        return line in self.comments and not self.without_comment(line).strip()

    def comment_lines_above(self, line: int) -> range:
        top = line
        while self.is_prose_line(top - 1):
            top -= 1
        return range(top, line)

    def is_prose_line(self, line: int) -> bool:
        return self.is_comment_line(line) and not DIRECTIVE.match(self.comments[line])

    def text_above(self, line: int) -> str:
        above = (self.comments[number] for number in self.comment_lines_above(line))
        return "\n".join(comment.removeprefix("#").strip() for comment in above)


@dataclass(frozen=True)
class PythonFile(Source):
    tree: ast.Module


def parse_python(path: str, text: str) -> PythonFile:
    tree = ast.parse(text, path)
    tokens = tokenize.generate_tokens(io.StringIO(text).readline)
    comments = {
        token.start[0]: token.string.rstrip() for token in tokens if token.type == tokenize.COMMENT
    }
    return PythonFile(path, text.split("\n"), comments, tree)


def parse_config(path: str, text: str) -> Source:
    lines = text.split("\n")
    comments = {number: config_comment(line) for number, line in enumerate(lines, start=1)}
    return Source(path, lines, {number: text for number, text in comments.items() if text})


def config_comment(line: str) -> str:
    if line.lstrip().startswith("#"):
        return line.strip()
    if '"""' in line or "'''" in line:
        return ""
    comment_after_a_space = re.search(r"\s(#.*)$", QUOTED.sub('""', line))
    return comment_after_a_space[1].strip() if comment_after_a_space else ""
