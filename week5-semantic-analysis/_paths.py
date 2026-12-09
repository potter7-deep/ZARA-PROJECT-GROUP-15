"""Make the earlier weeks' modules importable.

The week folders have hyphens in their names, so they are not Python packages.
Importing this module adds every ``weekN-*`` folder (and any sub-folder holding
``zara_parser.py``) to ``sys.path`` so that, for example, week 7 can simply write
``from zara_semantic import SemanticAnalyzer``.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _add(path: Path) -> None:
    text = str(path)
    if text not in sys.path:
        sys.path.append(text)          # append: the current folder keeps priority


for week in sorted(ROOT.glob("week*-*")):
    if not week.is_dir():
        continue
    _add(week)
    for sub in week.iterdir():         # in case week 1-4 was pushed inside a sub-folder
        if sub.is_dir() and (sub / "zara_parser.py").exists():
            _add(sub)
