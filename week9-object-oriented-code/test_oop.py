import unittest
from pathlib import Path

import _paths  # noqa: F401
from ir_interpreter import IRInterpreter
from zara_oop import class_layouts, compile_oop, resolve_methods

SAMPLES = Path(__file__).parent / "samples"


def compile_program(source):
    program, errors = compile_oop(source)
    if program is None:
        raise AssertionError(errors)
    return program


class ObjectOrientedCompilerTests(unittest.TestCase):
    def test_inheritance_and_virtual_dispatch_through_base_type(self):
        source = (
            'class Animal { func string speak() { return "animal"; } '
            'func string introduce() { return speak(); } } '
            'class Dog extends Animal { func string speak() { return "dog"; } } '
            "Dog dog = new Dog(); Animal animal = dog; "
            "string direct = animal.speak(); string nested = animal.introduce();"
        )
        values = IRInterpreter(compile_program(source)).run()
        self.assertEqual((values["direct"], values["nested"]), ("dog", "dog"))

    def test_subclass_initializer_runs_base_and_own_field_initializers(self):
        source = (
            "class Animal { int legs = 4; } "
            'class Dog extends Animal { string name = "Zara"; } '
            "Dog dog = new Dog();"
        )
        values = IRInterpreter(compile_program(source)).run()
        self.assertEqual(values["dog"].fields, {"legs": 4, "name": "Zara"})

    def test_layout_and_override_resolution(self):
        program = compile_program(
            "class Animal { int legs; func int speak() { return 1; } } "
            "class Dog extends Animal { string name; func int speak() { return 2; } "
            "func int fetch() { return 3; } }"
        )
        layouts = class_layouts(program)
        self.assertEqual(layouts["Animal"].fields, ("legs",))
        self.assertEqual(layouts["Dog"].fields, ("name",))
        self.assertEqual(resolve_methods(program, "Dog"),
                         {"speak": "Dog", "fetch": "Dog"})
        self.assertEqual(resolve_methods(program, "Animal"), {"speak": "Animal"})

    def test_unknown_class_method_report_fails_explicitly(self):
        with self.assertRaisesRegex(ValueError, "Unknown Zara class"):
            resolve_methods(compile_program("class Animal { }"), "Missing")

    def test_inheritance_sample_executes(self):
        source = (SAMPLES / "inheritance.zara").read_text()
        program = compile_program(source)
        values = IRInterpreter(program).run()
        self.assertEqual(
            (values["sound"], values["introduction"], values["legs"], values["name"]),
            ("woof", "woof", 4, "Zara"),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
