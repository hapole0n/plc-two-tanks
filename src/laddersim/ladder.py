"""Ladder diagrams as plain text: the parser.

A program is a list of tags followed by networks. A network is drawn with characters:

    NETWORK 1: motor with a holding contact
    |--[ Start ]--+--[/Stop ]--( Motor )--|
    |--[ Motor ]--+

`[ X ]` is a contact that is closed when X is 1, `[/X ]` one that is closed when X is 0. `( X )` is a coil, `(S X )`
sets,
`(R X )` resets. `[TON T1 45s ]` and `[TOF T1 5s ]` are timers and `[CTU C1 3 R=Reset ]` a counter: the current passes
them
while their output Q is 1. Wires are `-`, `|` and `+`. The first `|` of every line is the live rail.
"""

from __future__ import annotations

import heapq
import re
from dataclasses import dataclass, field
from pathlib import Path

KINDS = ("INPUT", "OUTPUT", "MEMORY")
_ELEMENT = re.compile(r"\[[^\]]*\]|\([^)]*\)")
_TIME = re.compile(r"^(\d+)(ms|s|m)$")


class LadderError(ValueError):
    """The text is not a ladder diagram that this program understands."""


@dataclass(frozen=True)
class Tag:
    name: str
    kind: str
    address: str
    comment: str = ""
    retain: bool = False


@dataclass(frozen=True)
class Element:
    """One contact, coil, timer or counter. left and right are the numbers of the wires it hangs on, 0 is the live
    rail.
    """

    kind: str  # NO, NC, COIL, S, R, TON, TOF, CTU
    name: str
    row: int
    col: int
    end: int
    left: int
    right: int
    preset: int = 0  # milliseconds for timers, a count for counters
    reset: str = ""


@dataclass
class Network:
    number: int
    title: str
    lines: list[str]
    elements: list[Element]  # in the order in which they are evaluated
    wires: dict[tuple[int, int], int]  # character position -> number of the wire


@dataclass
class Program:
    name: str
    tags: dict[str, Tag]
    networks: list[Network]
    boxes: dict[str, Element] = field(default_factory=dict)

    def names(self, kind: str) -> list[str]:
        return [t.name for t in self.tags.values() if t.kind == kind]


def milliseconds(text: str) -> int:
    m = _TIME.match(text)
    if not m:
        raise LadderError(f"not a time: {text!r}, write 500ms, 45s or 2m")
    return int(m[1]) * {"ms": 1, "s": 1000, "m": 60_000}[m[2]]


def _element(text: str) -> dict:
    inner = text[1:-1].strip()
    words = inner.split()
    if text[0] == "(":
        if len(words) == 2 and words[0] in ("S", "R"):
            return {"kind": words[0], "name": words[1]}
        if len(words) == 1:
            return {"kind": "COIL", "name": words[0]}
    elif words and words[0] in ("TON", "TOF") and len(words) == 3:
        return {"kind": words[0], "name": words[1], "preset": milliseconds(words[2])}
    elif words and words[0] == "CTU" and len(words) in (3, 4):
        reset = words[3].removeprefix("R=") if len(words) == 4 else ""
        return {"kind": "CTU", "name": words[1], "preset": int(words[2]), "reset": reset}
    elif len(words) == 1 or (len(words) == 2 and words[0] == "/"):
        name = "".join(words)
        return {"kind": "NC", "name": name[1:]} if name[0] == "/" else {"kind": "NO", "name": name}
    raise LadderError(f"cannot read {text!r}")


def _network(number: int, title: str, lines: list[str]) -> Network:
    width = max(len(x) for x in lines)
    grid = [x.ljust(width) for x in lines]
    found: list[tuple[int, int, int, dict]] = []
    for r, line in enumerate(grid):
        if line[0] != "|":
            raise LadderError(f"network {number}, line {r + 1}: the line does not start at the rail '|'")
        found += [(r, m.start(), m.end(), _element(m[0])) for m in _ELEMENT.finditer(line)]
        grid[r] = _ELEMENT.sub(lambda m: "#" * len(m[0]), line)
        strange = set(grid[r]) - set("|-+# ")
        if strange:
            raise LadderError(f"network {number}, line {r + 1}: unexpected {''.join(sorted(strange))!r}")

    def ways(r: int, c: int):
        here = grid[r][c]
        if here in "-+" or c == 0:
            for step in (-1, 1):
                if 0 <= c + step < width and grid[r][c + step] in "-+|" and (c + step == 0 or grid[r][c + step] != "|"):
                    yield r, c + step
        if here in "|+":
            for step in (-1, 1):
                if 0 <= r + step < len(grid) and grid[r + step][c] in "|+":
                    yield r + step, c

    wires: dict[tuple[int, int], int] = {(r, 0): 0 for r in range(len(grid))}
    todo, count = list(wires), 1
    for r in range(len(grid)):
        for c in range(width):
            if not todo and (r, c) not in wires and grid[r][c] in "-+|":
                wires[r, c] = count
                count += 1
                todo = [(r, c)]
            while todo:
                at = todo.pop()
                for n in ways(*at):
                    if n not in wires:
                        wires[n] = wires[at]
                        todo.append(n)
    elements = []
    for r, a, b, what in found:
        left, right = wires.get((r, a - 1)), wires.get((r, b))
        if left is None:
            raise LadderError(f"network {number}: nothing is connected on the left of {what['name']}")
        if right is None:
            count += 1
            right = count
        elements.append(Element(row=r, col=a, end=b, left=left, right=right, **what))
    return Network(number, title, lines, _order(number, elements), wires)


def _order(number: int, elements: list[Element]) -> list[Element]:
    """Every element after all elements that can feed it; where there is a choice, from the top and from the left."""
    waits = [sum(d.right == e.left for d in elements) if e.left else 0 for e in elements]
    ready = [(e.row, e.col, i) for i, e in enumerate(elements) if not waits[i]]
    heapq.heapify(ready)
    out = []
    while ready:
        e = elements[heapq.heappop(ready)[2]]
        out.append(e)
        for i, f in enumerate(elements):
            if f.left == e.right and f.left:
                waits[i] -= 1
                if not waits[i]:
                    heapq.heappush(ready, (f.row, f.col, i))
    if len(out) != len(elements):
        raise LadderError(f"network {number}: the wires form a loop")
    return out


def parse(text: str) -> Program:
    """Read a program. Raises LadderError with the number of the network when something does not fit."""
    name, tags, heads = "program", {}, []
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line or line.startswith("#"):
            continue
        word = line.split()[0]
        if word == "PROGRAM":
            name = line.split()[1]
        elif word in KINDS:
            _, tag, address, *rest = line.split(maxsplit=3)
            comment = rest[0] if rest else ""
            retain = comment.startswith("RETAIN")
            if tag in tags:
                raise LadderError(f"tag {tag} is declared twice")
            tags[tag] = Tag(tag, word, address, comment.removeprefix("RETAIN").strip(), retain)
        elif word == "NETWORK":
            m = re.match(r"NETWORK (\d+):?\s*(.*)", line)
            if not m:
                raise LadderError(f"cannot read {line!r}")
            heads.append((int(m[1]), m[2], []))
        elif line[0] == "|" and heads:
            heads[-1][2].append(line)
        else:
            raise LadderError(f"cannot read {line!r}")
    if len({t.address for t in tags.values()}) != len(tags):
        raise LadderError("two tags have the same address")
    program = Program(name, tags, [_network(n, t, rows) for n, t, rows in heads if rows])
    for net in program.networks:
        for e in net.elements:
            if e.kind in ("TON", "TOF", "CTU"):
                if e.name in program.boxes or e.name in tags:
                    raise LadderError(f"{e.name} is used twice")
                program.boxes[e.name] = e
    for net in program.networks:
        for e in net.elements:
            known = e.name in tags or e.name in program.boxes
            if not known or (e.reset and e.reset not in tags):
                raise LadderError(f"network {net.number}: {e.name if not known else e.reset} is not declared")
            if e.kind in ("COIL", "S", "R") and (e.name in program.boxes or tags[e.name].kind == "INPUT"):
                raise LadderError(f"network {net.number}: a coil cannot write {e.name}")
    return program


def load(path: str | Path) -> Program:
    return parse(Path(path).read_text(encoding="utf-8"))
