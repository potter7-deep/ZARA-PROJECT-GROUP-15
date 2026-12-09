import unittest

import _paths  # noqa: F401
from zara_parser import parse_source


class ParserTests(unittest.TestCase):
    def ok(self, src):
        ast, errs = parse_source(src)
        self.assertEqual(errs, [], src)
        return ast

    def bad(self, src):
        ast, errs = parse_source(src)
        self.assertIsNone(ast)
        self.assertTrue(errs, src)

    def test_valid(self):
        self.ok("int x = 1 - 2 * 3 / 4;")
        self.ok("if (a > b) { a = b; } else { b = a; }")
        self.ok("for (int i = 0; i > 5; i = i - 1) { x = x * 2; }")
        self.ok("for (;;) { }")
        self.ok("do { x = x - 1; } while (x > 0);")
        self.ok("func int f(int a, float b) { return a; }")
        self.ok("class A { int n; func m() { } } class B extends A { }")
        self.ok("a.b.c(1, 2)[0] = new Foo(3);")

    def test_precedence(self):
        ast = self.ok("x = 1 - 2 * 3;")
        assign = ast.children[0].children[0]
        minus = assign.children[1]
        self.assertEqual(minus.value, "-")
        self.assertEqual(minus.children[1].value, "*")

    def test_invalid(self):
        self.bad("int x = ;")
        self.bad("int x = 5")
        self.bad("if (x > 1 { }")
        self.bad("if x > 1 { }")
        self.bad("do { } while (x > 1)")
        self.bad("do { } (x > 1);")
        self.bad("for (int i = 0; i > 3) { }")
        self.bad("func f( { }")
        self.bad("func f() { return 1 }")
        self.bad("x + 1;")                  # '+' is a lexical error
        self.bad("1 = 2;")                  # invalid assignment target
        self.bad("class A { x = 1; }")
        self.bad("{ int x = 1;")            # unclosed block


if __name__ == "__main__":
    unittest.main(verbosity=1)
