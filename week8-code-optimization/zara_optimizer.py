"""Week 8 - conservative optimizations for Zara three-address code."""
from __future__ import annotations

import _paths  # noqa: F401

from copy import deepcopy
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from zara_ir import Const, IRFunction, IRProgram, Quad


@dataclass
class OptimizationStats:
    constants_folded: int = 0
    unreachable_instructions_removed: int = 0
    dead_instructions_removed: int = 0
    loop_invariants_hoisted: int = 0

    @property
    def instructions_removed(self) -> int:
        return self.unreachable_instructions_removed + self.dead_instructions_removed


def _is_branch(op: str) -> bool:
    return op in ("jmp", "jz", "jnz")


def _is_terminator(op: str) -> bool:
    return _is_branch(op) or op == "ret"


def _blocks(code: List[Quad]) -> List[Tuple[int, int]]:
    if not code:
        return []
    leaders = {0}
    for i, q in enumerate(code):
        if q.op == "label":
            leaders.add(i)
        if _is_terminator(q.op) and i + 1 < len(code):
            leaders.add(i + 1)
    starts = sorted(leaders)
    return [(start, starts[i + 1] if i + 1 < len(starts) else len(code))
            for i, start in enumerate(starts)]


def _label_blocks(code: List[Quad], blocks: List[Tuple[int, int]]) -> Dict[str, int]:
    result: Dict[str, int] = {}
    for block_index, (start, end) in enumerate(blocks):
        for q in code[start:end]:
            if q.op == "label":
                result[q.arg1] = block_index
    return result


def _successors(code: List[Quad], blocks: List[Tuple[int, int]]) -> List[Set[int]]:
    labels = _label_blocks(code, blocks)
    result: List[Set[int]] = []
    for i, (_, end) in enumerate(blocks):
        last = code[end - 1]
        next_block = i + 1 if i + 1 < len(blocks) else None
        succ: Set[int] = set()
        if last.op == "jmp":
            target = labels.get(last.arg1)
            if target is not None:
                succ.add(target)
        elif last.op in ("jz", "jnz"):
            target = labels.get(last.arg2)
            if target is not None:
                succ.add(target)
            if next_block is not None:
                succ.add(next_block)
        elif last.op != "ret" and next_block is not None:
            succ.add(next_block)
        result.append(succ)
    return result


def _read_names(q: Quad) -> Set[str]:
    op = q.op
    operands = []
    if op in ("copy", "param", "ret", "jz", "jnz", "i2f") or op.startswith("neg."):
        operands = [q.arg1]
    elif op.startswith(("mul.", "div.", "sub.", "gt.", "eq.")):
        operands = [q.arg1, q.arg2]
    elif op == "callm":
        operands = [q.arg1]
    elif op == "newarray":
        operands = [q.arg1]
    elif op == "aget":
        operands = [q.arg1, q.arg2]
    elif op == "aset":
        operands = [q.result, q.arg1, q.arg2]
    elif op == "getfield":
        operands = [q.arg1]
    elif op == "setfield":
        operands = [q.result, q.arg2]
    return {value for value in operands if isinstance(value, str)}


def _defined_name(q: Quad) -> Optional[str]:
    if q.op in ("copy", "i2f", "newarray", "newstack", "new", "aget", "getfield",
                "call", "callm") or q.op.startswith(
                    ("mul.", "div.", "sub.", "gt.", "eq.", "neg.")):
        return q.result
    return None


def _replace_reads(q: Quad, constants: Dict[str, Const]) -> None:
    def replace(value):
        return constants.get(value, value) if isinstance(value, str) else value

    if q.op in ("copy", "param", "ret", "jz", "jnz", "i2f") or q.op.startswith("neg."):
        q.arg1 = replace(q.arg1)
    elif q.op.startswith(("mul.", "div.", "sub.", "gt.", "eq.")):
        q.arg1, q.arg2 = replace(q.arg1), replace(q.arg2)
    elif q.op == "callm":
        q.arg1 = replace(q.arg1)
    elif q.op == "newarray":
        q.arg1 = replace(q.arg1)
    elif q.op == "aget":
        q.arg1, q.arg2 = replace(q.arg1), replace(q.arg2)
    elif q.op == "aset":
        q.arg1, q.arg2 = replace(q.arg1), replace(q.arg2)
    elif q.op == "getfield":
        q.arg1 = replace(q.arg1)
    elif q.op == "setfield":
        q.arg2 = replace(q.arg2)


def _evaluate(q: Quad):
    a = q.arg1.value if isinstance(q.arg1, Const) else None
    b = q.arg2.value if isinstance(q.arg2, Const) else None
    if not isinstance(q.arg1, Const) or (
            q.op.startswith(("mul.", "div.", "sub.", "gt.", "eq.")) and
            not isinstance(q.arg2, Const)):
        return None

    try:
        if q.op.startswith("mul."):
            value = a * b
        elif q.op.startswith("sub."):
            value = a - b
        elif q.op.startswith("gt."):
            value = int(a > b)
        elif q.op.startswith("eq."):
            value = int(a == b)
        elif q.op.startswith("neg."):
            value = -a
        elif q.op == "i2f":
            value = float(a)
        elif q.op.startswith("div."):
            if b == 0:
                return None
            suffix = q.op.split(".", 1)[1]
            if suffix == "i" or (suffix == "a" and isinstance(a, int) and isinstance(b, int)):
                quotient = abs(a) // abs(b)
                value = quotient if (a < 0) == (b < 0) else -quotient
            else:
                value = a / b
        else:
            return None
    except (ArithmeticError, TypeError, ValueError):
        return None
    return Const(value)


def _fold_constants(code: List[Quad]) -> int:
    folded = 0
    out: List[Quad] = []
    for start, end in _blocks(code):
        constants: Dict[str, Const] = {}
        for q in code[start:end]:
            _replace_reads(q, constants)

            if q.op.startswith(("mul.", "div.", "sub.", "gt.", "eq.", "neg.")) or q.op == "i2f":
                value = _evaluate(q)
                if value is not None and q.result is not None:
                    q.op, q.arg1, q.arg2 = "copy", value, None
                    constants[q.result] = value
                    folded += 1
                elif q.result is not None:
                    constants.pop(q.result, None)
            elif q.op == "copy" and q.result is not None:
                if isinstance(q.arg1, Const):
                    constants[q.result] = q.arg1
                else:
                    constants.pop(q.result, None)
            else:
                defined = _defined_name(q)
                if defined is not None:
                    constants.pop(defined, None)

            if q.op in ("call", "callm", "setfield", "aset"):
                constants.clear()

            if q.op in ("jz", "jnz") and isinstance(q.arg1, Const):
                should_jump = bool(q.arg1.value)
                if (q.op == "jz" and not should_jump) or (q.op == "jnz" and should_jump):
                    q.op, q.arg1 = "jmp", q.arg2
                    q.arg2 = None
                else:
                    continue
            out.append(q)
    code[:] = out
    return folded


def _prune_unreachable(code: List[Quad]) -> int:
    blocks = _blocks(code)
    if not blocks:
        return 0
    successors = _successors(code, blocks)
    reachable = set()
    pending = [0]
    while pending:
        current = pending.pop()
        if current in reachable:
            continue
        reachable.add(current)
        pending.extend(successors[current] - reachable)

    kept = [q for i, (start, end) in enumerate(blocks) if i in reachable
            for q in code[start:end]]
    removed = len(code) - len(kept)
    referenced = set()
    for q in kept:
        if q.op == "jmp":
            referenced.add(q.arg1)
        elif q.op in ("jz", "jnz"):
            referenced.add(q.arg2)
    code[:] = [q for q in kept if q.op != "label" or q.arg1 in referenced]
    return removed


def _removable(q: Quad) -> bool:
    if q.op in ("copy", "i2f", "neg.i", "neg.f"):
        return True
    if q.op.startswith(("mul.", "sub.", "gt.", "eq.")):
        suffix = q.op.split(".", 1)[1]
        return suffix in ("i", "f", "s", "o")
    return False


def _dead_code_elimination(code: List[Quad]) -> int:
    blocks = _blocks(code)
    if not blocks:
        return 0
    successors = _successors(code, blocks)
    uses: List[Set[str]] = []
    definitions: List[Set[str]] = []
    for start, end in blocks:
        used: Set[str] = set()
        defined: Set[str] = set()
        for q in code[start:end]:
            used.update(_read_names(q) - defined)
            name = _defined_name(q)
            if name is not None:
                defined.add(name)
        uses.append(used)
        definitions.append(defined)

    live_in = [set() for _ in blocks]
    live_out = [set() for _ in blocks]
    changed = True
    while changed:
        changed = False
        for i in range(len(blocks) - 1, -1, -1):
            new_out = set().union(*(live_in[s] for s in successors[i])) if successors[i] else set()
            new_in = uses[i] | (new_out - definitions[i])
            if new_out != live_out[i] or new_in != live_in[i]:
                live_out[i], live_in[i] = new_out, new_in
                changed = True

    kept_blocks: List[List[Quad]] = []
    removed = 0
    for i, (start, end) in enumerate(blocks):
        live = set(live_out[i])
        selected: List[Quad] = []
        for q in reversed(code[start:end]):
            defined = _defined_name(q)
            safe_destination = defined is not None and not defined.startswith("@")
            if _removable(q) and safe_destination and defined not in live:
                removed += 1
                continue
            selected.append(q)
            if defined is not None:
                live.discard(defined)
            live.update(_read_names(q))
        kept_blocks.append(list(reversed(selected)))
    code[:] = [q for block in kept_blocks for q in block]
    return removed


def _loop_backedges(code: List[Quad]) -> List[Tuple[int, int, str]]:
    labels = {q.arg1: i for i, q in enumerate(code) if q.op == "label"}
    loops = []
    for i, q in enumerate(code):
        target = q.arg1 if q.op == "jmp" else q.arg2 if q.op in ("jz", "jnz") else None
        if target in labels and labels[target] <= i:
            loops.append((labels[target], i, target))
    return sorted(loops, key=lambda loop: loop[1] - loop[0])


def _licm_candidate(q: Quad) -> bool:
    if q.result is None or not q.result.startswith("t") or not q.result[1:].isdigit():
        return False
    if q.op == "i2f":
        return True
    if "." not in q.op:
        return False
    base, suffix = q.op.split(".", 1)
    if base in ("mul", "sub", "gt"):
        return suffix in ("i", "f")
    if base == "neg":
        return suffix in ("i", "f")
    if base == "eq":
        return suffix in ("i", "f", "s", "o")
    return False


def _loop_invariant_code_motion(code: List[Quad]) -> int:
    total_hoisted = 0
    while True:
        moved = False
        for start, end, header in _loop_backedges(code):
            loop = code[start:end + 1]
            loop_defs = {name for q in loop if (name := _defined_name(q)) is not None}
            has_call = any(q.op in ("call", "callm") for q in loop)
            written_globals = {q.result[1:] for q in loop
                               if q.op == "copy" and q.result and q.result.startswith("@")}

            labels = {q.arg1: i for i, q in enumerate(code) if q.op == "label"}
            enters_body = False
            for i, q in enumerate(code):
                target = q.arg1 if q.op == "jmp" else q.arg2 if q.op in ("jz", "jnz") else None
                if target not in labels:
                    continue
                target_index = labels[target]
                if start < target_index <= end and not start <= i <= end:
                    enters_body = True
                    break
            if enters_body:
                continue

            invariant_temps: Set[str] = set()
            candidates: List[Quad] = []
            progress = True
            while progress:
                progress = False
                for q in loop:
                    if q in candidates or not _licm_candidate(q):
                        continue
                    operands = _read_names(q)
                    invariant = True
                    for operand in operands:
                        if operand in loop_defs and operand not in invariant_temps:
                            invariant = False
                            break
                        if operand.startswith("@") and (
                                operand[1:] in written_globals or has_call):
                            invariant = False
                            break
                    if invariant:
                        candidates.append(q)
                        invariant_temps.add(q.result)
                        progress = True

            if not candidates:
                continue

            # Insert a preheader so external branches execute the moved instructions,
            # while loop backedges continue to target the original header.
            preheader = "__opt_preheader_1"
            all_labels = {q.arg1 for q in code if q.op == "label"}
            suffix = 1
            while preheader in all_labels:
                suffix += 1
                preheader = f"__opt_preheader_{suffix}"
            candidate_ids = {id(q) for q in candidates}
            for i, q in enumerate(code):
                if start <= i <= end:
                    continue
                if q.op == "jmp" and q.arg1 == header:
                    q.arg1 = preheader
                elif q.op in ("jz", "jnz") and q.arg2 == header:
                    q.arg2 = preheader
            header_index = next(i for i, q in enumerate(code)
                                if q.op == "label" and q.arg1 == header)
            code[:] = [q for q in code if id(q) not in candidate_ids]
            header_index = next(i for i, q in enumerate(code)
                                if q.op == "label" and q.arg1 == header)
            code[header_index:header_index] = [
                Quad("label", preheader),
                *candidates,
            ]
            total_hoisted += len(candidates)
            moved = True
            break
        if not moved:
            return total_hoisted


class IROptimizer:
    """Optimize an IRProgram without mutating the caller's original program."""

    def optimize(self, program: IRProgram) -> Tuple[IRProgram, OptimizationStats]:
        optimized = deepcopy(program)
        stats = OptimizationStats()
        for function in optimized.functions.values():
            self._optimize_function(function, stats)
        return optimized, stats

    @staticmethod
    def _optimize_function(function: IRFunction, stats: OptimizationStats) -> None:
        while True:
            before = (stats.constants_folded, stats.unreachable_instructions_removed,
                      stats.dead_instructions_removed, stats.loop_invariants_hoisted)
            stats.constants_folded += _fold_constants(function.code)
            stats.unreachable_instructions_removed += _prune_unreachable(function.code)
            stats.loop_invariants_hoisted += _loop_invariant_code_motion(function.code)
            stats.unreachable_instructions_removed += _prune_unreachable(function.code)
            stats.dead_instructions_removed += _dead_code_elimination(function.code)
            after = (stats.constants_folded, stats.unreachable_instructions_removed,
                     stats.dead_instructions_removed, stats.loop_invariants_hoisted)
            if before == after:
                break


def optimize_program(program: IRProgram) -> Tuple[IRProgram, OptimizationStats]:
    return IROptimizer().optimize(program)
