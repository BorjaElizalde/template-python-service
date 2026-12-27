# From the python-service template: change the template, not this copy.
import ast
from collections.abc import Iterator

from practice import Edit, Finding, short
from source import PythonFile, added_code

VALIDATORS = ("model_validate", "validate_python")


def check(edit: Edit, file: PythonFile) -> Iterator[Finding]:
    if edit.rel.startswith("tests/"):
        return
    added = added_code(edit, unchecked_reads(file.tree))
    if not added:
        return
    text = (
        "Stopped by the practices hook, JSON rule (JSON from outside in .claude/rules/). This edit"
        f" adds a `.json()` whose result does not go straight into a model: `{short(added[0])}`."
        " Put the call inside the validator of a Pydantic model that declares only the fields the"
        " code reads: `Order.model_validate(response.json())`, or"
        " `TypeAdapter(list[Order]).validate_python(response.json())` for a list. An answer stored"
        " as it came takes `TypeAdapter(JsonValue).validate_python(response.json())`, and one that"
        " is only printed takes `response.text`. A project without Pydantic adds it with"
        " `uv add pydantic`."
    )
    yield Finding("stop", text)


def unchecked_reads(tree: ast.Module) -> Iterator[int]:
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    validations = [call for call in calls if method(call) in VALIDATORS]
    validated = {node for validation in validations for node in ast.walk(validation)}
    for call in calls:
        if method(call) == "json" and not call.args and call not in validated:
            yield call.func.end_lineno or call.lineno


def method(call: ast.Call) -> str:
    return call.func.attr if isinstance(call.func, ast.Attribute) else ""
