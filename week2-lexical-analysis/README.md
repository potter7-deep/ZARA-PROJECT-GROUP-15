# Week 2 - Lexical analysis

| File | Purpose |
|------|---------|
| `zara_lexer.py` | Regex lexer: keywords, types, identifiers, literals, operators, delimiters; lexical error detection |
| `lex_main.py` | Demo: print tokens or a summary |
| `test_lexer.py` | Unit tests |
| `samples/` | `valid.zara`, `lex_errors.zara` |

Zara's only operators are `= == * / - >` (no `+` or `<`), so `+` is a lexical error.

    python lex_main.py samples/valid.zara
    python lex_main.py all
    python -m unittest test_lexer -v
