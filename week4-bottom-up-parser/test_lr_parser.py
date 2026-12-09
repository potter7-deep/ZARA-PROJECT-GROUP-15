import unittest

import _paths  # noqa: F401
from pathlib import Path

from zara_lr_parser import build_tables, parse_source_lr
from zara_parser import parse_source

SAMPLES = Path(__file__).parent / "samples"


def find(node, kind, min_children=0):
    """First node of this kind (depth-first) with at least min_children children."""
    if node.kind == kind and len(node.children) >= min_children:
        return node
    for c in node.children:
        hit = find(c, kind, min_children)
        if hit:
            return hit


def shape(n):
    """Operator structure of a parse tree, e.g. (1 - (2 * 3))."""
    if n.kind == "Token":
        return n.value
    kids = [shape(c) for c in n.children]
    return kids[0] if len(kids) == 1 else "(" + " ".join(kids) + ")"


def expr_tree(src):
    tree, errs = parse_source_lr(src)
    assert tree is not None, errs
    return find(tree, "expr", 2)


class BottomUpParserTests(unittest.TestCase):
    def test_accepts_and_rejects_same_as_recursive_descent(self):
        for f in [str(x) for x in SAMPLES.glob("*.zara")]:
            with open(f) as fh:
                src = fh.read()
            self.assertEqual(parse_source_lr(src)[0] is None, parse_source(src)[0] is None, f)

    def test_error_position(self):
        _, errs = parse_source_lr("int x = 1;\nif (x > 1 { }")
        self.assertIn("line 2, col 11", errs[0])

    def test_error_messages_match_recursive_descent(self):
        for name in ("invalid1", "invalid2", "invalid3", "invalid4", "invalid5"):
            with open(SAMPLES / f"{name}.zara") as fh:
                src = fh.read()
            self.assertEqual(parse_source_lr(src)[1], parse_source(src)[1], name)

    def test_precedence_and_associativity(self):
        self.assertEqual(shape(expr_tree("1 - 2 * 3;")), "(1 - (2 * 3))")
        self.assertEqual(shape(expr_tree("1 - 2 - 3;")), "((1 - 2) - 3)")
        self.assertEqual(shape(expr_tree("a = b = 1;")), "(a = (b = 1))")
        self.assertEqual(shape(expr_tree("1 > 2 == 3;")), "((1 > 2) == 3)")
        self.assertEqual(shape(expr_tree("-a * b;")), "((- a) * b)")

    def test_dangling_else_binds_to_nearest_if(self):
        tree, errs = parse_source_lr("if (a) if (b) x = 1; else x = 2;")
        self.assertEqual(errs, [])
        outer = find(tree, "ifStmt")
        self.assertEqual(len(outer.children), 5)             # if ( expr ) stmt : NO else
        inner = find(outer.children[4], "ifStmt")
        self.assertEqual(len(inner.children), 7)             # the inner if owns the else

    def test_conflicts_are_reported_and_resolved(self):
        t = build_tables()
        self.assertTrue(any("else" in c and "SHIFT" in c for c in t.conflicts))
        self.assertFalse(any("reduce/reduce" in c for c in t.conflicts))

    def test_invalid_assignment_target(self):
        self.assertIsNone(parse_source_lr("1 = 2;")[0])


if __name__ == "__main__":
    unittest.main(verbosity=1)
