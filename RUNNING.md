# How to run Zara

Requires Python 3.8 or newer. No packages to install. Run every command from the repository root.

## 1. Write a program

Save it in a `.zara` file, e.g. `hello.zara`:

```
// Recursion, if / else, calls
func int fact(int n) {
    if (n > 1) { return n * fact(n - 1); }
    return 1;
}
int result = fact(5);
```

Language summary: types `int float string array stack` (or a class name); operators
`=  ==  *  /  -  >` only (there is no `+` or `<`); `if/else`, `do { } while ( );`,
`for ( ; ; )`; `func [type] name(params) { }`; `class A extends B { fields, methods }`;
`new A()`; arrays `[1, 2]`, `a[0]`; stacks `st.push(x)`. Zara has no print statement, so
`run` shows the final value of every global variable.

## 2. Run it

    python zara.py run FILE

    $ python zara.py run week7-intermediate-representation/samples/factorial.zara
    final values of global variables:
      result = 120

## 3. Other stages

| Command | What it does |
|---------|--------------|
| `python zara.py tokens FILE` | Week 2: tokens and lexical errors |
| `python zara.py parse FILE [--lr] [--tree]` | Weeks 3-4: syntax check, recursive descent or `--lr` (bottom-up); `--tree` prints the tree |
| `python zara.py check FILE [--symbols]` | Week 5: types, names, calls, returns, classes |
| `python zara.py ir FILE [--table]` | Week 7: three-address code (`--table` shows quadruples) |
| `python zara.py optimize FILE [--run]` | Week 8: optimize the IR, show before/after, optionally execute |
| `python zara.py oop FILE` | Week 9: report class hierarchy and execute objects and methods |
| `python zara.py run FILE` | Compile and execute the code |
| `python zara.py test` | All unit tests (every week plus repository checks) |
| `python zara.py demo` | Every week's demo on its sample programs |

Errors are printed with line (and column) numbers and the command exits with status 1.
Try `python zara.py check week5-semantic-analysis/samples/sem_error2_types.zara`.

## 4. Per-week tools

Each folder has its own script and README, run from inside that folder (add `all` to run
its samples):

| Folder | Script |
|--------|--------|
| `week1-symbol-table` | `python symtable_main.py` |
| `week2-lexical-analysis` | `python lex_main.py FILE` |
| `week3-recursive-descent-parser` | `python parse_main.py FILE [--ast]` |
| `week4-bottom-up-parser` | `python lr_main.py FILE [--tree]`, `python lr_main.py lrdemo` |
| `week5-semantic-analysis` | `python semantic_main.py FILE [--symbols] [--types]` |
| `week6-syntax-directed-translation` | `python sdt_main.py FILE [--tree]`, `--sdd` |
| `week7-intermediate-representation` | `python ir_main.py FILE [--table] [--run]` |
| `week8-code-optimization` | `python opt_main.py FILE [--run]`, `python opt_main.py all` |
| `week9-object-oriented-code` | `python oop_main.py FILE`, `python oop_main.py all` |

Weeks 6 and 7 translate to postfix and three-address code respectively. Week 8
optimizes that IR, while Week 9 demonstrates the existing class and inheritance pipeline.
Weeks 10 and 11 remain to be implemented.
