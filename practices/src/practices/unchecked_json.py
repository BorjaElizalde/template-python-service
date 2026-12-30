import ast
from collections.abc import Iterator

from practices.findings import Finding, Rule
from practices.source import PythonFile

VALIDATORS = ("model_validate", "validate_python")
UNCHECKED_JSON = Rule(
    "unchecked-json",
    (
        "The result of this `.json()` does not go straight into a model (Code Style in"
        " .claude/rules/). Put the call inside the validator of a Pydantic model that declares only"
        " the fields the code reads: `Order.model_validate(response.json())`, or"
        " `TypeAdapter(list[Order]).validate_python(response.json())` for a list. An answer stored"
        " as it came takes `TypeAdapter(JsonValue).validate_python(response.json())`, and one that"
        " is only printed takes `response.text`. A project without Pydantic adds it with"
        " `uv add pydantic`."
    ),
)


def check(file: PythonFile) -> Iterator[Finding]:
    if file.path.startswith("tests/"):
        return
    calls = [node for node in ast.walk(file.tree) if isinstance(node, ast.Call)]
    validations = [call for call in calls if method(call) in VALIDATORS]
    validated = {node for validation in validations for node in ast.walk(validation)}
    reads = [call for call in calls if method(call) == "json" and not call.args]
    for read in reads:
        if read not in validated:
            yield file.finding(read.func.end_lineno or read.lineno, UNCHECKED_JSON)


def method(call: ast.Call) -> str:
    return call.func.attr if isinstance(call.func, ast.Attribute) else ""
