# Zara compiler front-end (Python 3.8+, no dependencies)

| Week | File | What it does |
|------|------|--------------|
| 1 | `zara_symbols.py` | Scoped symbol table: add / update / search / retrieve |
| 2 | `zara_lexer.py`   | Regex lexer + lexical error detection |
| 3 | `zara_parser.py`  | Recursive descent parser (grammar in the file header) |
| 4 | `zara_lr_parser.py` | Table-driven SLR(1) shift-reduce parser; reports and resolves conflicts |

    python main.py all                       # run every demo
    python main.py symtable                  # Week 1
    python main.py lex samples/valid.zara    # Week 2
    python main.py parse samples/valid.zara --ast   # Week 3
    python main.py lr samples/valid.zara --tree     # Week 4
    python main.py lrdemo                    # Week 4 trace + conflicts
    python -m unittest test_zara -v          # unit tests

Zara's only operators are `= == * / - >` (no `+` or `<`), so `+` is reported as a lexical error.

## Week 4: how ambiguity is resolved

The bottom-up grammar writes expressions in the natural ambiguous form
(`expr -> expr OP expr`) and `if` with an optional `else`, so the generated
tables contain shift/reduce conflicts. They are settled when the tables are built:

1. **Precedence / associativity** (low to high): `=` (right), `==`, `>`, `-`, `* /`
   (left), unary `-`, then call / `.` / `[]`. Rule precedence above the lookahead's
   means reduce; below means shift; equal means reduce if left-associative, shift if right.
2. **Dangling else**: no precedence applies, so the default *prefer shift* rule makes
   `else` bind to the nearest `if`.

There are no reduce/reduce conflicts. `python main.py lrdemo` prints the full list.
