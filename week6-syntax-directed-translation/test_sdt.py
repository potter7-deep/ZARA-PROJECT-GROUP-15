import unittest
from pathlib import Path

import _paths  # noqa: F401
import ztypes as zt
from zara_sdt import annotated_tree, fold, sdd_table, translate_source

SAMPLES = Path(__file__).parent / "samples"


def translate(src):
    ast, tr, errs = translate_source(src)
    assert errs == [], errs
    return ast, tr


def init_expr(src):
    """The (translated) initializer of the last declaration in `src`."""
    ast, _ = translate(src)
    return ast.children[-1].children[1]


class FoldTests(unittest.TestCase):
    def test_int_division_truncates_toward_zero(self):
        self.assertEqual(fold("/", 7, 2), 3)
        self.assertEqual(fold("/", -7, 2), -3)
        self.assertEqual(fold("/", 7, -2), -3)
        self.assertEqual(fold("/", 7.0, 2), 3.5)
        self.assertIsNone(fold("/", 1, 0))

    def test_other_operators(self):
        self.assertEqual(fold("*", 3, 4), 12)
        self.assertEqual(fold("-", 3, 4), -1)
        self.assertEqual(fold(">", 3, 2), 1)
        self.assertEqual(fold(">", 2, 3), 0)
        self.assertEqual(fold("==", "a", "a"), 1)


class ExpressionAttributeTests(unittest.TestCase):
    def test_constant_folding_respects_precedence(self):
        e = init_expr("int a = 10 - 4 * 2;")
        self.assertEqual(e.val, 2)
        self.assertEqual(e.postfix, "10 4 2 * -")

    def test_non_constant_has_no_value(self):
        e = init_expr("int x = 3; int y = x * 2;")
        self.assertIsNone(e.val)
        self.assertEqual(e.postfix, "x 2 *")

    def test_unary_and_division(self):
        self.assertEqual(init_expr("int n = -7 / 2;").val, -3)
        self.assertEqual(init_expr("float h = 7 / 2.0;").val, 3.5)

    def test_division_by_variable_zero_is_not_folded(self):
        self.assertIsNone(init_expr("int z = 0; int x = 5 / z;").val)

    def test_comparisons(self):
        self.assertEqual(init_expr("int g = 3 > 2;").val, 1)
        self.assertEqual(init_expr("int g = 2 > 3;").val, 0)
        self.assertEqual(init_expr("int e = \"a\" == \"a\";").val, 1)

    def test_postfix_forms(self):
        _, tr = translate("class C { func int f() { return 1; } } C c = new C(); int r = c.f(); "
                          "array a = [1, 2]; int v = a[1]; c.f(); a[0] = 5;")
        text = "\n".join(tr.lines)
        self.assertIn("c new C/0 init:C", text)
        self.assertIn("r c .f call/0 init:int", text)
        self.assertIn("a 1 2 array/2 init:array<int>", text)
        self.assertIn("v a 1 [] init:int", text)
        self.assertIn("a 0 [] 5 =", text)


class ConversionTests(unittest.TestCase):
    def test_declaration_widens_int_to_float(self):
        e = init_expr("float f = 3;")
        self.assertEqual(e.kind, "Convert")
        self.assertEqual(e.ztype, zt.FLOAT)
        self.assertEqual(e.val, 3.0)
        self.assertIsInstance(e.val, float)
        self.assertEqual(e.postfix, "3 i2f")

    def test_expression_is_converted_as_a_whole(self):
        e = init_expr("float f = 10 - 4 * 2;")
        self.assertEqual(e.kind, "Convert")
        self.assertEqual(e.children[0].kind, "Binary")
        self.assertEqual(e.val, 2.0)

    def test_mixed_operands(self):
        e = init_expr("float r = 2.5; float m = r * 2;")
        self.assertEqual([c.kind for c in e.children], ["Identifier", "Convert"])
        self.assertEqual(e.postfix, "r 2 i2f *")
        self.assertEqual(e.ztype, zt.FLOAT)

    def test_no_conversion_when_types_match(self):
        self.assertEqual(init_expr("int a = 1; int b = a * 2;").kind, "Binary")
        self.assertEqual(init_expr("float f = 1.5;").kind, "Float")

    def test_assignment_inherits_target_type(self):
        ast, _ = translate("float f; f = 4;")
        assign = ast.children[1].children[0]
        self.assertEqual(assign.children[1].kind, "Convert")

    def test_call_arguments_and_return_are_converted(self):
        ast, tr = translate("func float g(float a, int b) { return b; } float r = g(1, 2);")
        func, call_decl = ast.children
        self.assertEqual(func.children[-1].children[0].children[0].kind, "Convert")   # return b
        call = call_decl.children[1]
        self.assertEqual([c.kind for c in call.children[1:]], ["Convert", "Int"])

    def test_array_literal_elements_are_unified(self):
        e = init_expr("array a = [1, 2.5];")
        self.assertEqual([c.kind for c in e.children], ["Convert", "Float"])
        self.assertEqual(e.ztype, zt.array_of(zt.FLOAT))

    def test_comparison_of_mixed_types_converts_operand(self):
        e = init_expr("int i = 1; int c = i > 2.5;")
        self.assertEqual(e.children[0].kind, "Convert")
        self.assertEqual(e.ztype, zt.INT)


class StatementListingTests(unittest.TestCase):
    def test_control_flow_listing(self):
        _, tr = translate((SAMPLES / "control_flow.zara").read_text())
        text = "\n".join(tr.lines)
        for expected in ["func abs(int n) -> int", "n 0 > if", "n neg return", "endif",
                         "for", "i 0 > test", "i i 1 - = update", "endfor",
                         "do", "total 0 > while"]:
            self.assertIn(expected, text)

    def test_whole_sample_programs_translate(self):
        for f in SAMPLES.glob("*.zara"):
            ast, tr, errs = translate_source(f.read_text())
            self.assertEqual(errs, [], f.name)
            self.assertTrue(tr.lines)

    def test_errors_from_earlier_phases_are_reported(self):
        ast, tr, errs = translate_source("int x = 1.5;")
        self.assertIsNone(ast)
        self.assertIn("Semantic error", errs[0])
        ast, tr, errs = translate_source("int x = ;")
        self.assertIn("Syntax error", errs[0])


class DisplayTests(unittest.TestCase):
    def test_annotated_tree_shows_attributes(self):
        ast, _ = translate("int a = 1 - 2 * 3;")
        text = annotated_tree(ast)
        self.assertIn("Binary: -   [type=int, val=-5]", text)

    def test_sdd_table_lists_inherited_attribute(self):
        self.assertIn(".expected = T.type (inherited)", sdd_table())


if __name__ == "__main__":
    unittest.main(verbosity=1)
