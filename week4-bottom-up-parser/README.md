# Week 4 - Bottom-up parser

| File | Purpose |
|------|---------|
| `zara_lr_parser.py` | Table-driven SLR(1) shift-reduce parser; builds its own tables and reports/resolves conflicts |
| `lr_main.py` | Demo: parse a file, show a shift/reduce trace and the conflict report |
| `test_lr_parser.py` | Unit tests (precedence, dangling else, error messages, agreement with Week 3) |
| `samples/` | `valid.zara`, `invalid1..5.zara`, `lex_errors.zara` |

Uses the Week 2 lexer and Week 3 `Node`.

    python lr_main.py samples/valid.zara --tree
    python lr_main.py lrdemo
    python lr_main.py all
    python -m unittest test_lr_parser -v

## How ambiguity is resolved

The grammar writes expressions in the natural ambiguous form (`expr -> expr OP expr`) and
`if` with an optional `else`, so the generated tables contain shift/reduce conflicts. They
are settled when the tables are built:

1. **Precedence / associativity** (low to high): `=` (right), `==`, `>`, `-`, `* /` (left),
   unary `-`, then call / `.` / `[]`. Rule precedence above the lookahead's means reduce;
   below means shift; equal means reduce if left-associative, shift if right.
2. **Dangling else**: no precedence applies, so the default *prefer shift* rule makes `else`
   bind to the nearest `if`.

There are no reduce/reduce conflicts. `python lr_main.py lrdemo` prints the full list.
