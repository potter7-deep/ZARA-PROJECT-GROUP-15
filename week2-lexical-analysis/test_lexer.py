import unittest

import _paths  # noqa: F401
from zara_lexer import Lexer


def kinds(src):
    toks, errs = Lexer(src).tokenize()
    return [(t.kind, t.value) for t in toks[:-1]], errs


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


if __name__ == "__main__":
    unittest.main(verbosity=1)
