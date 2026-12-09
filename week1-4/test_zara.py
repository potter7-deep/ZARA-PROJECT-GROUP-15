import unittest
from zara_lexer import Lexer
from zara_parser import parse_source
from zara_lr_parser import parse_source_lr, build_tables
from zara_symbols import SymbolTable, SymbolTableError


def kinds(src):
    toks, errs = Lexer(src).tokenize()
    return [(t.kind, t.value) for t in toks[:-1]], errs


class SymbolTableTests(unittest.TestCase):
    def test_add_search_retrieve_update(self):
        st = SymbolTable()
        st.add("x", "int", value=1)
        self.assertEqual(st.retrieve("x").value, 1)
        st.update("x", 2)
        self.assertEqual(st.search("x").value, 2)
        self.assertIsNone(st.search("y"))

    def test_errors(self):
        st = SymbolTable()
        st.add("x", "int")
        with self.assertRaises(SymbolTableError): st.add("x", "float")
        with self.assertRaises(SymbolTableError): st.update("x", "s")
        with self.assertRaises(SymbolTableError): st.retrieve("nope")

    def test_scopes(self):
        st = SymbolTable()
        st.add("x", "int", value=1)
        st.enter_scope("f"); st.add("x", "string", value="a")
        self.assertEqual(st.retrieve("x").type, "string")
        st.exit_scope()
        self.assertEqual(st.retrieve("x").type, "int")


class LexerTests(unittest.TestCase):
    def test_token_kinds(self):
        toks, errs = kinds('int x = 3.5 * y == "hi";')
        self.assertEqual(errs, [])
        self.assertEqual([k for k, _ in toks],
                         ["TYPE", "ID", "OP", "FLOAT", "OP", "ID", "OP", "STRING", "DELIM"])

    def test_keywords_vs_identifiers(self):
        toks, _ = kinds("if iffy for forx do while")
        self.assertEqual([k for k, _ in toks],
                         ["KEYWORD", "ID", "KEYWORD", "ID", "KEYWORD", "KEYWORD"])

    def test_eq_vs_assign(self):
        toks, _ = kinds("= == > - * /")
        self.assertEqual([v for _, v in toks], ["=", "==", ">", "-", "*", "/"])

    def test_errors(self):
        for src in ["a + b", "1.2.3", "12abc", '"open', "/* open", "x # y"]:
            _, errs = kinds(src)
            self.assertEqual(len(errs), 1, src)

    def test_positions(self):
        toks, _ = Lexer("int a;\n  int b;").tokenize()
        self.assertEqual((toks[3].line, toks[3].col), (2, 3))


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
        import glob
        for f in glob.glob("samples/*.zara"):
            with open(f) as fh:
                src = fh.read()
            self.assertEqual(parse_source_lr(src)[0] is None, parse_source(src)[0] is None, f)

    def test_error_position(self):
        _, errs = parse_source_lr("int x = 1;\nif (x > 1 { }")
        self.assertIn("line 2, col 11", errs[0])

    def test_error_messages_match_recursive_descent(self):
        for name in ("invalid1", "invalid2", "invalid3", "invalid4", "invalid5"):
            with open(f"samples/{name}.zara") as fh:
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
