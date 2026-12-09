import unittest
from pathlib import Path

import _paths  # noqa: F401
from ir_interpreter import IRInterpreter, IRRuntimeError, run_source
from zara_ir import Const, Quad, compile_to_ir
from zara_symbols import ZaraStack

SAMPLES = Path(__file__).parent / "samples"


def ir(src):
    program, errors = compile_to_ir(src)
    assert program is not None, errors
    return program


def main_text(src):
    return ir(src).functions["__main__"].pretty()


class QuadFormatTests(unittest.TestCase):
    def test_printing(self):
        self.assertEqual(str(Quad("mul.i", "a", Const(2), "t1")), "t1 = mul.i a, 2")
        self.assertEqual(str(Quad("copy", Const("hi"), result="@s")), '@s = "hi"')
        self.assertEqual(str(Quad("jz", "t1", "L2")), "jz t1, L2")
        self.assertEqual(str(Quad("call", "f", None, "t3", 2)), "t3 = call f, 2")
        self.assertEqual(str(Quad("aset", Const(0), "v", "arr")), "arr[0] = v")
        self.assertEqual(str(Quad("setfield", "n", Const(1), "this")), "this.n = 1")
        self.assertEqual(str(Const(2.5)), "2.5")
        self.assertEqual(str(Const(None)), "null")


class GenerationShapeTests(unittest.TestCase):
    def test_expression_uses_temps_and_precedence(self):
        text = main_text("int a = 10 - 4 * 2;")
        self.assertLess(text.index("mul.i"), text.index("sub.i"))
        self.assertIn("t1 = mul.i 4, 2", text)
        self.assertIn("t2 = sub.i 10, t1", text)
        self.assertIn("@a = t2", text)

    def test_conversion_becomes_i2f(self):
        self.assertIn("i2f 3", main_text("float f = 3;"))
        self.assertIn("mul.f", main_text("float r = 2.5; float m = r * 2;"))

    def test_if_else_layout(self):
        text = main_text("int x = 1; int y; if (x > 0) { y = 1; } else { y = 2; }")
        for part in ["gt.i @x, 0", "jz t1, L1", "jmp L2", "L1:", "L2:"]:
            self.assertIn(part, text)

    def test_loops_layout(self):
        text = main_text("int n = 3; do { n = n - 1; } while (n > 0);")
        self.assertIn("jnz", text)
        text = main_text("for (int i = 0; i > 1; i = i - 1) { }")
        self.assertIn("jz", text)
        self.assertIn("jmp L1", text)

    def test_function_and_method_naming(self):
        p = ir("func int f(int a) { return a; } class C { int n; func int get() { return n; } }")
        self.assertEqual(list(p.functions), ["__main__", "f", "C.__init__", "C.get"])
        self.assertEqual(p.functions["C.get"].params, ["this"])
        self.assertIn("t1 = this.n", p.functions["C.get"].pretty())
        self.assertEqual(p.classes, {"C": None})

    def test_new_calls_init_and_subclass_init_calls_base(self):
        p = ir("class A { int x = 1; } class B extends A { int y = 2; } B b = new B();")
        self.assertIn("call A.__init__, 1", p.functions["B.__init__"].pretty())
        self.assertIn("call B.__init__, 1", p.functions["__main__"].pretty())

    def test_quad_table_and_count(self):
        p = ir("int a = 1 - 2;")
        table = p.quad_table()
        self.assertIn("sub.i", table)
        self.assertIn("RESULT", table)
        self.assertEqual(p.instruction_count(), 2)

    def test_errors_are_returned_not_raised(self):
        program, errors = compile_to_ir("int x = 1.5;")
        self.assertIsNone(program)
        self.assertIn("Semantic error", errors[0])

    def test_samples_compile(self):
        for f in SAMPLES.glob("*.zara"):
            program, errors = compile_to_ir(f.read_text())
            self.assertEqual(errors, [], f.name)
            self.assertGreater(program.instruction_count(), 0)


class ExecutionTests(unittest.TestCase):
    """Run the generated code: it must compute what the Zara program means."""

    def test_arithmetic_and_precedence(self):
        g = run_source("int a = 10 - 4 * 2; int b = (10 - 4) * 2; int n = -7 / 2; int m = 7 / -2;")
        self.assertEqual((g["a"], g["b"], g["n"], g["m"]), (2, 12, -3, -3))

    def test_float_arithmetic_and_conversion(self):
        g = run_source("float f = 3; float h = 7 / 2.0; float m = 2.5 * 2 - 1;")
        self.assertEqual((g["f"], g["h"], g["m"]), (3.0, 3.5, 4.0))
        self.assertIsInstance(g["f"], float)

    def test_comparisons_and_strings(self):
        g = run_source('int a = 3 > 2; int b = 2 > 3; int c = "x" == "x"; int d = "x" == "y"; int e = 1 == 1.0;')
        self.assertEqual([g[k] for k in "abcde"], [1, 0, 1, 0, 1])

    def test_recursion(self):
        g = run_source("func int fact(int n) { if (n > 1) { return n * fact(n - 1); } return 1; } "
                       "int r = fact(6);")
        self.assertEqual(g["r"], 720)

    def test_mutual_recursion_and_forward_calls(self):
        g = run_source("func int even(int n) { if (n == 0) { return 1; } return odd(n - 1); } "
                       "func int odd(int n) { if (n == 0) { return 0; } return even(n - 1); } "
                       "int a = even(10); int b = even(7);")
        self.assertEqual((g["a"], g["b"]), (1, 0))

    def test_nested_call_arguments(self):
        g = run_source("func int sub2(int a, int b) { return a - b; } "
                       "int r = sub2(sub2(10, 3), sub2(5, 4));")
        self.assertEqual(g["r"], 6)

    def test_loops(self):
        g = run_source("int t = 0; for (int i = 5; i > 0; i = i - 1) { t = t - -i; } "
                       "int c = 3; do { c = c - 1; } while (c > 0);")
        self.assertEqual((g["t"], g["c"]), (15, 0))

    def test_do_while_runs_body_once(self):
        self.assertEqual(run_source("int c = 0; do { c = c - -1; } while (0);")["c"], 1)

    def test_for_without_condition_and_return_inside_loop(self):
        g = run_source("func int first() { for (;;) { return 42; } } int v = first();")
        self.assertEqual(g["v"], 42)

    def test_arrays(self):
        g = run_source("array a = [1, 2, 3]; a[1] = 20; int x = a[1]; int n = a.length(); a.push(4); "
                       "int m = a.length();")
        self.assertEqual((g["x"], g["n"], g["m"]), (20, 3, 4))
        self.assertEqual(g["a"], [1, 20, 3, 4])

    def test_float_array_elements_are_converted(self):
        g = run_source("array a = [1, 2.5];")
        self.assertEqual(g["a"], [1.0, 2.5])
        self.assertIsInstance(g["a"][0], float)

    def test_stacks(self):
        g = run_source("stack s; s.push(1); s.push(2); int a = s.pop(); int b = s.peek(); "
                       "int sz = s.size(); int e = s.is_empty();")
        self.assertEqual((g["a"], g["b"], g["sz"], g["e"]), (2, 1, 1, 0))
        self.assertIsInstance(g["s"], ZaraStack)

    def test_scoping_and_shadowing(self):
        g = run_source("int x = 1; int y = 0; "
                       "{ int x = 2; y = x; } "
                       "int after = x;")
        self.assertEqual((g["x"], g["y"], g["after"]), (1, 2, 1))

    def test_local_shadows_global_inside_function(self):
        g = run_source("int v = 5; func int f() { int v = 9; return v; } int r = f(); int s = v;")
        self.assertEqual((g["r"], g["s"]), (9, 5))

    def test_user_variable_named_like_a_temp(self):
        g = run_source("func int f(int t1) { int t2 = t1 * 2; return t2 - t1; } int r = f(21);")
        self.assertEqual(g["r"], 21)

    def test_globals_visible_in_functions(self):
        g = run_source("int total = 0; func add(int k) { total = total - -k; } add(2); add(3);")
        self.assertEqual(g["total"], 5)

    def test_default_values(self):
        g = run_source("int i; float f; string s; array a; stack st; class C { } C c;")
        self.assertEqual((g["i"], g["f"], g["s"], g["a"], g["c"]), (0, 0.0, "", [], None))
        self.assertTrue(g["st"].is_empty())

    def test_objects_fields_and_methods(self):
        g = run_source("class P { int x = 3; int y; func int sum() { return x - -y; } "
                       "func setY(int v) { y = v; } } "
                       "P p = new P(); p.setY(4); int s = p.sum(); int px = p.x; p.x = 10; int s2 = p.sum();")
        self.assertEqual((g["s"], g["px"], g["s2"]), (7, 3, 14))

    def test_inheritance_and_virtual_dispatch(self):
        g = run_source(
            "class A { int n = 1; func int who() { return 1; } func int call() { return who(); } } "
            "class B extends A { int m = 2; func int who() { return 2; } func int both() { return n - -m; } } "
            "B b = new B(); A a = b; int w = a.who(); int c = a.call(); int both = b.both();")
        self.assertEqual((g["w"], g["c"], g["both"]), (2, 2, 3))

    def test_field_shadowing_a_global_name(self):
        g = run_source("int n = 100; class A { int n = 1; func int get() { return n; } } "
                       "A a = new A(); int r = a.get();")
        self.assertEqual(g["r"], 1)

    def test_inherited_field_beats_global_of_same_name(self):
        g = run_source("int n = 100; class A { int n = 1; } class B extends A { func int get() { return n; } } "
                       "B b = new B(); int r = b.get();")
        self.assertEqual(g["r"], 1)

    def test_object_equality_is_by_reference(self):
        g = run_source("class A { } A a = new A(); A b = new A(); A c = a; "
                       "int x = a == b; int y = a == c;")
        self.assertEqual((g["x"], g["y"]), (0, 1))

    def test_whole_valid_sample(self):
        g = run_source((SAMPLES / "valid.zara").read_text())
        self.assertEqual(g["count"], 0)
        self.assertEqual(g["nums"], [7, 2, 3, 4])
        self.assertEqual(len(g["history"]), 1)
        self.assertEqual(g["rex"].fields["breed"], "Labrador")
        self.assertEqual(g["rex"].fields["legs"], 4)

    def test_objects_sample(self):
        g = run_source((SAMPLES / "objects.zara").read_text())
        self.assertEqual((g["heard"], g["feet"], g["top"], g["left"]), ("Woof", 8, 8, 1))


class RuntimeErrorTests(unittest.TestCase):
    def assert_runtime_error(self, src, text, **kw):
        with self.assertRaises(IRRuntimeError) as ctx:
            run_source(src, **kw)
        self.assertIn(text, str(ctx.exception))

    def test_division_by_zero(self):
        self.assert_runtime_error("int z = 0; int x = 1 / z;", "division by zero")
        self.assert_runtime_error("float z = 0.0; float x = 1.5 / z;", "division by zero")

    def test_array_bounds(self):
        self.assert_runtime_error("array a = [1]; int x = a[3];", "out of range")
        self.assert_runtime_error("array a = [1]; a[-1] = 2;", "out of range")

    def test_empty_stack(self):
        self.assert_runtime_error("stack s; int x = s.pop();", "empty stack")

    def test_null_object(self):
        self.assert_runtime_error("class A { int n; } A a; int x = a.n;", "null")
        self.assert_runtime_error("class A { func f() { } } A a; a.f();", "null")

    def test_infinite_loop_is_stopped(self):
        self.assert_runtime_error("for (;;) { }", "step limit", max_steps=1000)


if __name__ == "__main__":
    unittest.main(verbosity=1)
