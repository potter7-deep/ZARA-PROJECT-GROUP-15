import unittest

import _paths  # noqa: F401
from zara_symbols import SymbolTable, SymbolTableError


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


if __name__ == "__main__":
    unittest.main(verbosity=1)
