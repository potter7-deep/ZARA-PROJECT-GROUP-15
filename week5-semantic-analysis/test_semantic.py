import unittest
from pathlib import Path

import _paths  # noqa: F401
import ztypes as zt
from zara_semantic import analyze_source

SAMPLES = Path(__file__).parent / "samples"


def errors_of(src):
    ast, errs, _ = analyze_source(src)
    assert ast is not None, f"program should parse: {errs}"
    return errs


class ZTypesTests(unittest.TestCase):
    def test_original_api_unchanged(self):
        self.assertEqual(str(zt.array_of(zt.INT)), "array<int>")
        self.assertEqual(str(zt.stack_of(zt.STRING)), "stack<string>")
        self.assertEqual(str(zt.class_type("Dog")), "Dog")
        self.assertTrue(zt.is_numeric(zt.FLOAT))
        self.assertFalse(zt.is_numeric(zt.STRING))

    def test_assignable(self):
        self.assertTrue(zt.is_assignable(zt.FLOAT, zt.INT))
        self.assertFalse(zt.is_assignable(zt.INT, zt.FLOAT))
        self.assertFalse(zt.is_assignable(zt.INT, zt.VOID))
        self.assertTrue(zt.is_assignable(zt.INT, zt.ERROR))
        self.assertTrue(zt.is_assignable(zt.array_of(zt.ANY), zt.array_of(zt.INT)))
        self.assertFalse(zt.is_assignable(zt.array_of(zt.FLOAT), zt.array_of(zt.INT)))

    def test_unify_and_numeric(self):
        self.assertEqual(zt.unify([zt.INT, zt.FLOAT]), zt.FLOAT)
        self.assertIsNone(zt.unify([zt.STRING, zt.INT]))
        self.assertEqual(zt.common_numeric(zt.INT, zt.INT), zt.INT)
        self.assertEqual(zt.common_numeric(zt.INT, zt.FLOAT), zt.FLOAT)

    def test_builtin_methods(self):
        params, ret = zt.builtin_method(zt.stack_of(zt.INT), "push")
        self.assertEqual((params, ret), ([zt.INT], zt.VOID))
        self.assertEqual(zt.builtin_method(zt.array_of(zt.INT), "length"), ([], zt.INT))
        self.assertIsNone(zt.builtin_method(zt.INT, "push"))


class ValidProgramTests(unittest.TestCase):
    def test_week_1_4_sample_is_valid(self):
        self.assertEqual(errors_of((SAMPLES / "valid.zara").read_text()), [])

    def test_assorted_valid_programs(self):
        for src in [
            "int x = 1; float y = x; y = y - 2 * 3.5;",
            "array a = [1, 2.5]; float f = a[0];",
            "func int f(int a) { if (a > 0) { return 1; } else { return 2; } }",
            "func int g(int a) { do { return a; } while (a > 0); }",
            "class A { int n = 1; func int get() { return n; } } class B extends A { func int twice() { return get() * 2; } }",
            "class A { } class B extends A { } A x = new B();",
            "stack s; s.push(1); int v = s.pop(); int e = s.is_empty();",
            "string s = \"a\"; int same = s == \"b\";",
            "int x = 1; { int x = 2; } for (int i = 0; i > 3; i = i - 1) { int x = i; }",
            "func f() { return; }",
            "func int forever() { for (;;) { } }",
            "func int fact(int n) { if (n > 1) { return n * fact(n - 1); } return 1; }",
        ]:
            self.assertEqual(errors_of(src), [], src)


class ErrorTests(unittest.TestCase):
    def assert_error(self, src, text, count=1):
        errs = errors_of(src)
        self.assertEqual(len(errs), count, f"{src!r} -> {errs}")
        self.assertIn(text, errs[0], src)

    def test_names(self):
        self.assert_error("x = 1;", "'x' is not declared")
        self.assert_error("int x; int x;", "already declared")
        self.assert_error("int y = f(1);", "Function 'f' is not declared")
        self.assert_error("int x = 1; func int f() { return x; } int f = 2;", "already declared")

    def test_scoping(self):
        self.assert_error("{ int inner = 1; } inner = 2;", "'inner' is not declared")
        self.assert_error("for (int i = 0; i > 1; i = i - 1) { } i = 3;", "'i' is not declared")
        self.assert_error("func int f(int a) { int a = 1; return a; }", "already declared")

    def test_types(self):
        self.assert_error("int x = 1.5;", "Cannot initialise 'x' of type int")
        self.assert_error("float f = \"s\";", "Cannot initialise")
        self.assert_error("int x; x = \"s\";", "Cannot assign")
        self.assert_error("string s = 1 * \"a\";", "needs numeric operands")
        self.assert_error("int x = -\"a\";", "Unary '-'")
        self.assert_error("int z = 1 == \"a\";", "Cannot compare")
        self.assert_error("int x = 4 / 0;", "Division by zero")
        self.assert_error("Foo f;", "Unknown type 'Foo'")

    def test_no_cascading_errors(self):
        self.assert_error("int y = ghost * 2 - 1;", "'ghost' is not declared")
        self.assert_error("Foo f; f = f;", "Unknown type 'Foo'")

    def test_conditions(self):
        self.assert_error("string s; if (s) { }", "Condition must be numeric")
        self.assert_error("string s; do { } while (s);", "Condition must be numeric")
        self.assert_error("string s; for (; s; ) { }", "Condition must be numeric")

    def test_arrays_and_stacks(self):
        self.assert_error("int n; n[0] = 1;", "Cannot index")
        self.assert_error("array a = [1]; int x = a[\"i\"];", "index must be int")
        self.assert_error("array a = [1, \"two\"];", "same type")
        self.assert_error("stack s; s.fly();", "no method 'fly'")
        self.assert_error("stack s; s.push();", "expects 1 argument")
        self.assert_error("array a = [1]; a.push(\"x\");", "expects int")

    def test_calls(self):
        base = "func int add(int a, int b) { return a - b; } "
        self.assert_error(base + "int r = add(1);", "expects 2 argument(s) but 1")
        self.assert_error(base + "int r = add(1, \"x\");", "Argument 2")
        self.assert_error("int x = 1; x();", "is a variable, not a function")
        self.assert_error("func f() { } int x = f();", "Cannot initialise")

    def test_returns(self):
        self.assert_error("func int f() { }", "must return a value")
        self.assert_error("func int f(int a) { if (a > 0) { return 1; } }", "every path")
        self.assert_error("func int f() { return \"s\"; }", "returns int but")
        self.assert_error("func f() { return 1; }", "void and cannot return")
        self.assert_error("func int f() { return; }", "must return a value of type int")
        self.assert_error("return 1;", "outside of a function")
        self.assert_error("func int f(int a) { for (; a > 0; ) { return 1; } }", "every path")

    def test_classes(self):
        cls = "class A { int n; func int get() { return n; } } A a = new A(); "
        self.assert_error(cls + "int x = a.m;", "has no field 'm'")
        self.assert_error(cls + "a.nope();", "has no method 'nope'")
        self.assert_error(cls + "a.n();", "is a field of A")
        self.assert_error(cls + "int x = a.get;", "is a method of A")
        self.assert_error("class B extends Missing { }", "Base class 'Missing'")
        self.assert_error("class A { } class A { }", "already declared")
        self.assert_error("class A { } A a = new A(1);", "no constructor parameters")
        self.assert_error("A a = new A();", "Unknown type 'A'", count=2)
        self.assert_error("class A { } class B extends A { } B b = new A();", "Cannot initialise")

    def test_inheritance_rules(self):
        ok = "class A { int n = 1; } class B extends A { func int f() { return n; } } "
        self.assertEqual(errors_of(ok + "A a = new B(); B b = new B(); int v = b.n;"), [])
        self.assert_error(ok + "B b = new A();", "Cannot initialise")

    def test_errors_sorted_by_line(self):
        errs = errors_of("int a = 1.5;\nint b = ghost;\nstring s = 3;\n")
        self.assertEqual([e.split(":")[0] for e in errs],
                         ["Semantic error at line 1", "Semantic error at line 2",
                          "Semantic error at line 3"])

    def test_bad_syntax_is_reported_not_analyzed(self):
        ast, errs, analyzer = analyze_source("int x = ;")
        self.assertIsNone(ast)
        self.assertIsNone(analyzer)
        self.assertIn("Syntax error", errs[0])


class AnnotationTests(unittest.TestCase):
    def test_expression_types_are_annotated(self):
        ast, errs, _ = analyze_source("int i = 2; float f = i * 2.5; array a = [1, 2];")
        self.assertEqual(errs, [])
        decl_i, decl_f, decl_a = ast.children
        self.assertEqual(decl_f.children[1].ztype, zt.FLOAT)
        self.assertEqual(decl_f.ztype, zt.FLOAT)
        self.assertEqual(decl_a.ztype, zt.array_of(zt.INT))      # refined from the initializer

    def test_bindings(self):
        ast, errs, _ = analyze_source(
            "int g = 1;\n"
            "class A { int n = 2; }\n"
            "class B extends A { func int f(int p) { int q = p; return g - n - q; } }")
        self.assertEqual(errs, [])
        method = ast.children[2].children[-1].children[0]
        body = method.children[-1]
        ret = body.children[1]
        binary = ret.children[0]                    # (g - n) - q
        self.assertEqual(binary.children[1].binding, "local")       # q
        self.assertEqual(binary.children[0].children[0].binding, "global")   # g
        self.assertEqual(binary.children[0].children[1].binding, "field")    # n (inherited)

    def test_call_annotations(self):
        ast, errs, _ = analyze_source(
            "func int sq(int n) { return n * n; } stack s; int r = sq(2); s.push(r);")
        self.assertEqual(errs, [])
        self.assertEqual(ast.children[2].children[1].call_kind, "function")
        self.assertEqual(ast.children[3].children[0].call_kind, "builtin")

    def test_symbol_report_shows_full_types(self):
        _, _, analyzer = analyze_source("array a = [1, 2]; stack s;")
        report = analyzer.symbol_report()
        self.assertIn("array<int>", report)
        self.assertIn("stack<any>", report)


if __name__ == "__main__":
    unittest.main(verbosity=1)
