"""Cyclomatic complexity from a Tree-sitter syntax tree.

Complexity = 1 + the number of decision points in a function: every place where the code
can take one of two paths. A function with no branches scores 1; above 10 is hard to test.
This follows the usual counting (the same rules as the radon and mccabe tools).
"""

from tree_sitter import Node

# Each of these adds one possible path through the code.
DECISION_NODES = frozenset(
    {
        "if_statement",
        "elif_clause",
        "for_statement",
        "while_statement",
        "except_clause",
        "conditional_expression",  # a if cond else b
        "case_clause",  # match ... case
        "for_in_clause",  # the "for" inside a comprehension
        "if_clause",  # the "if" inside a comprehension
    }
)

# A nested function or class is measured on its own, not added to its parent.
NESTED_SCOPES = frozenset({"function_definition", "class_definition", "lambda"})


def cyclomatic_complexity(function_node: Node) -> int:
    body = function_node.child_by_field_name("body")
    if body is None:
        return 1
    count = 1
    stack = list(body.children)
    while stack:  # a loop instead of recursion: deep code cannot hit Python's recursion limit
        node = stack.pop()
        if node.type in NESTED_SCOPES:
            continue
        if node.type in DECISION_NODES:
            count += 1
        elif node.type == "boolean_operator":  # each `and` / `or` is a short-circuit branch
            count += 1
        stack.extend(node.children)
    return count
