import unittest

import _paths  # noqa: F401
from ir_interpreter import IRInterpreter, IRRuntimeError, run_source
from zara_ir import compile_to_ir
from zara_optimizer import optimize_program


def compile_ir(source):
    program, errors = compile_to_ir(source)
    if program is None:
        raise AssertionError(errors)
    return program


class OptimizerTests(unittest.TestCase):
    def test_constant_folding_and_dead_temporaries(self):
        program = compile_ir("int result = 2 * 3 - 1;")
        optimized, stats = optimize_program(program)
        self.assertGreaterEqual(stats.constants_folded, 2)
        self.assertLess(optimized.instruction_count(), program.instruction_count())
        self.assertEqual(IRInterpreter(optimized).run()["result"], 5)

    def test_constant_branch_removes_unreachable_arm(self):
        program = compile_ir("int result = 0; if (1 > 0) { result = 7; } else { result = 9; }")
        optimized, stats = optimize_program(program)
        self.assertGreater(stats.unreachable_instructions_removed, 0)
        self.assertEqual(IRInterpreter(optimized).run()["result"], 7)

    def test_loop_invariant_is_hoisted_and_result_is_preserved(self):
        source = (
            "int factor = 4; int remaining = 3; int total = 0; "
            "do { int repeated = factor * 5; total = total - -repeated; "
            "remaining = remaining - 1; } while (remaining > 0);"
        )
        program = compile_ir(source)
        optimized, stats = optimize_program(program)
        self.assertGreater(stats.loop_invariants_hoisted, 0)
        self.assertEqual(IRInterpreter(program).run(), IRInterpreter(optimized).run())
        self.assertEqual(IRInterpreter(optimized).run()["total"], 60)

    def test_optimizer_does_not_mutate_input(self):
        program = compile_ir("int result = 2 * 3;")
        original = program.pretty()
        optimize_program(program)
        self.assertEqual(program.pretty(), original)

    def test_division_by_zero_remains_a_runtime_error(self):
        source = "int zero = 0; int result = 1 / zero;"
        program = compile_ir(source)
        optimized, _ = optimize_program(program)
        with self.assertRaisesRegex(IRRuntimeError, "division by zero"):
            IRInterpreter(optimized).run()

    def test_dynamic_numeric_temporary_is_kept_live(self):
        source = "array values; values.push(3); int result = -values[0];"
        program = compile_ir(source)
        optimized, _ = optimize_program(program)
        self.assertEqual(IRInterpreter(program).run(), IRInterpreter(optimized).run())
        self.assertEqual(IRInterpreter(optimized).run()["result"], -3)

    def test_sample_matches_unoptimized_execution(self):
        from pathlib import Path

        sample = Path(__file__).parent / "samples" / "optimization.zara"
        program = compile_ir(sample.read_text())
        optimized, stats = optimize_program(program)
        self.assertGreater(stats.constants_folded, 0)
        self.assertGreater(stats.loop_invariants_hoisted, 0)
        self.assertEqual(IRInterpreter(program).run(), IRInterpreter(optimized).run())
        self.assertEqual(run_source(sample.read_text())["total"], 60)


if __name__ == "__main__":
    unittest.main(verbosity=2)
