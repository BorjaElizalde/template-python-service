# From the python-service template: change the template, not this copy.
import ast
import io
import re
import tokenize
from collections.abc import Iterable
from dataclasses import dataclass

from practice import Edit

# A comment that tells a tool something, rather than a reader.
DIRECTIVE = re.compile(
    r"#\s*(fmt|noqa|type|pyright|nosec|pragma|ruff|jscpd|gitleaks:allow)\b|#!", re.IGNORECASE
)
QUOTED = re.compile(r"\"(\\.|[^\"\\])*\"|'(\\.|[^'\\])*'")


@dataclass(frozen=True)
class PythonFile:
    tree: ast.Module
    # The comment on each line that has one, from its `#`, by the line's index.
    comments: dict[int, str]


def parse_python(lines: list[str]) -> PythonFile | None:
    text = "\n".join(lines)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return None
    tokens = tokenize.generate_tokens(io.StringIO(text).readline)
    comments = {
        token.start[0] - 1: token.string.rstrip()
        for token in tokens
        if token.type == tokenize.COMMENT
    }
    return PythonFile(tree, comments)


def line_comment(line: str) -> str | None:
    # A `#` glued to the text before it is no comment in YAML or a recipe (`url: x.test/#frag`).
    if line.lstrip().startswith("#"):
        return line.strip()
    if '"""' in line or "'''" in line:
        return None
    match = re.search(r"\s(#.*)$", QUOTED.sub('""', line))
    return match.group(1).strip() if match else None


def text_comments(lines: list[str]) -> dict[int, str]:
    return {at: comment for at, line in enumerate(lines) if (comment := line_comment(line))}


def comments_above(lines: list[str], at: int, comments: dict[int, str]) -> str:
    # Where a reason goes that does not fit on its line, without each line's `#`.
    block = comment_block_above(lines, at, comments)
    return "\n".join(re.sub(r"^#\s?", "", comments[line_at]) for line_at in block)


def comment_block_above(lines: list[str], at: int, comments: dict[int, str]) -> range:
    # The lines directly above `at` that hold only a comment, up to a directive.
    top = at
    while (
        (comment := comments.get(top - 1)) is not None
        and lines[top - 1].lstrip().startswith("#")
        and not DIRECTIVE.match(comment)
    ):
        top -= 1
    return range(top, at)


def plain_comment(comment: str) -> bool:
    prose = re.match(r"#\s*[`'\"(\[]*[a-z0-9]", comment, re.IGNORECASE)
    return prose is not None and not DIRECTIVE.match(comment)


def added_code(edit: Edit, nodes: Iterable[ast.expr | ast.excepthandler]) -> list[str]:
    # The line of each node the edit adds, unless it only gave an old line a comment or took one.
    before = {without_comment(line) for line in edit.removed}
    lines = [
        edit.new[node.lineno - 1]
        for node in sorted(nodes, key=lambda node: node.lineno)
        if node.lineno - 1 in edit.added_at
    ]
    return [line for line in lines if without_comment(line) not in before]


def without_comment(line: str) -> str:
    return re.sub(r"\s*#.*$", "", line).strip()
