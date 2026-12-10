"""Reads Python source into a syntax tree with Tree-sitter and pulls out its structure.

Tree-sitter never runs the code: it only reads text. It also keeps going after a syntax
error, so a broken file still gives us most of its functions; we mark it "partial".
"""

from functools import cache

import tree_sitter_python
from tree_sitter import Language, Node, Parser

from app.analysis.complexity import cyclomatic_complexity
from app.analysis.types import ClassInfo, FunctionInfo, ImportInfo, ParsedFile
from app.models.enums import ParseStatus


@cache
def _parser() -> Parser:
    # Built once per process: loading the grammar is the slow part.
    return Parser(Language(tree_sitter_python.language()))


def _text(node: Node | None) -> str:
    return node.text.decode("utf-8", errors="replace") if node and node.text else ""


def _line(node: Node) -> int:
    return node.start_point.row + 1  # Tree-sitter counts rows from 0; editors from 1


def parse_python(path: str, source: bytes) -> ParsedFile:
    tree = _parser().parse(source)
    root = tree.root_node
    result = ParsedFile(path=path, status=ParseStatus.PARSED)
    if root.has_error:
        result.status = ParseStatus.PARTIAL
        result.error = f"Syntax error near line {_first_error_line(root)}"
    _walk(root, result, scope=[])
    return result


def _walk(node: Node, result: ParsedFile, scope: list[str]) -> None:
    """Visit the tree, remembering which classes and functions we are inside."""
    for child in node.children:
        kind = child.type
        if kind == "decorated_definition":
            definition = child.child_by_field_name("definition")
            if definition is not None:
                _definition(definition, result, scope)
        elif kind in ("function_definition", "class_definition"):
            _definition(child, result, scope)
        elif kind == "import_statement":
            _plain_import(child, result)
        elif kind == "import_from_statement":
            _from_import(child, result)
        else:
            _walk(child, result, scope)  # e.g. an `if TYPE_CHECKING:` block


def _definition(node: Node, result: ParsedFile, scope: list[str]) -> None:
    name = _text(node.child_by_field_name("name"))
    if not name:  # the name itself is broken (only in partial files)
        return
    if node.type == "class_definition":
        bases = node.child_by_field_name("superclasses")
        result.classes.append(
            ClassInfo(
                name=name,
                start_line=_line(node),
                end_line=node.end_point.row + 1,
                bases=tuple(_text(b) for b in bases.named_children) if bases else (),
            )
        )
    else:
        result.functions.append(
            FunctionInfo(
                name=name,
                qualified_name=".".join([*scope, name]),
                start_line=_line(node),
                end_line=node.end_point.row + 1,
                complexity=cyclomatic_complexity(node),
                calls=_calls(node),
            )
        )
    body = node.child_by_field_name("body")
    if body is not None:
        _walk(body, result, [*scope, name])


def _calls(function_node: Node) -> tuple[str, ...]:
    """Names this function calls, in order, without duplicates. Calls inside nested
    functions belong to those functions."""
    body = function_node.child_by_field_name("body")
    found: dict[str, None] = {}  # a dict keeps insertion order and drops duplicates
    stack = list(reversed(body.children)) if body else []
    while stack:
        node = stack.pop()
        if node.type in ("function_definition", "class_definition"):
            continue
        if node.type == "call":
            target = node.child_by_field_name("function")
            if target is not None and target.type in ("identifier", "attribute"):
                found[_text(target)] = None
        stack.extend(reversed(node.children))
    return tuple(found)


def _plain_import(node: Node, result: ParsedFile) -> None:
    # import os, app.payment as pay  ->  two ImportInfo with level 0
    for name_node in node.children_by_field_name("name"):
        target = (
            name_node.child_by_field_name("name")
            if name_node.type == "aliased_import"
            else name_node
        )
        module = _text(target)
        if module:
            result.imports.append(ImportInfo(module=module, names=(), level=0, line=_line(node)))


def _from_import(node: Node, result: ParsedFile) -> None:
    # from ..pkg import a, b as c  ->  module="pkg", level=2, names=("a", "b")
    module_node = node.child_by_field_name("module_name")
    level = 0
    module = _text(module_node)
    if module_node is not None and module_node.type == "relative_import":
        prefix = next((c for c in module_node.children if c.type == "import_prefix"), None)
        level = len(_text(prefix))
        dotted = next((c for c in module_node.children if c.type == "dotted_name"), None)
        module = _text(dotted)
    names: list[str] = []
    for name_node in node.children_by_field_name("name"):
        target = (
            name_node.child_by_field_name("name")
            if name_node.type == "aliased_import"
            else name_node
        )
        names.append(_text(target))
    if any(c.type == "wildcard_import" for c in node.children):
        names.append("*")
    result.imports.append(
        ImportInfo(module=module, names=tuple(names), level=level, line=_line(node))
    )


def _first_error_line(root: Node) -> int:
    stack = [root]
    while stack:
        node = stack.pop()
        if node.is_error or node.is_missing:
            return _line(node)
        if node.has_error:
            stack.extend(reversed(node.children))
    return 1
