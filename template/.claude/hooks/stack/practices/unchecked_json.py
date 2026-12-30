# From the python-service template: change the template, not this copy.
import ast
from collections import Counter
from collections.abc import Iterator

from practice import Edit, Finding, short
from source import PythonFile, without_comment

VALIDATORS = ("model_validate", "validate_python")


def check(edit: Edit, new: PythonFile, old: PythonFile | None) -> Iterator[Finding]:
    if edit.rel.startswith("tests/"):
        return
    before = unchecked_reads(edit.old, old) if old else map(without_comment, edit.old)
    added = Counter(unchecked_reads(edit.new, new)) - Counter(before)
    if not added:
        return
    reads = "\n".join(f"- `{short(line)}`" for line in added)
    text = (
        "Stopped by the practices hook, JSON rule (Code Style in .claude/rules/). This edit"
        f" adds a `.json()` whose result does not go straight into a model:\n{reads}\n"
        "Put the call inside the validator of a Pydantic model that declares only the fields the"
        " code reads: `Order.model_validate(response.json())`, or"
        " `TypeAdapter(list[Order]).validate_python(response.json())` for a list. An answer stored"
        " as it came takes `TypeAdapter(JsonValue).validate_python(response.json())`, and one that"
        " is only printed takes `response.text`. A project without Pydantic adds it with"
        " `uv add pydantic`."
    )
    yield Finding("stop", text)


def unchecked_reads(lines: list[str], file: PythonFile) -> Iterator[str]:
    calls = [node for node in ast.walk(file.tree) if isinstance(node, ast.Call)]
    validations = [call for call in calls if method(call) in VALIDATORS]
    validated = {node for validation in validations for node in ast.walk(validation)}
    reads = [call for call in calls if method(call) == "json" and not call.args]
    for read in reads:
        if read not in validated:
            yield without_comment(lines[(read.func.end_lineno or read.lineno) - 1])


def method(call: ast.Call) -> str:
    return call.func.attr if isinstance(call.func, ast.Attribute) else ""
