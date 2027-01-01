"""Structured text (IEC 61131-3): export of a ladder program and a small interpreter that runs such a file.

The interpreter knows BOOL variables, TON, TOF and CTU, assignments, IF, and the operators NOT, AND, XOR and OR.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping

from .ladder import LadderError, Network, Program, milliseconds


class StError(ValueError):
    """The text is not structured text that this program understands."""


# export
# -----------------------------------------------------------------------------------------------------------------
def _any(parts: list[str]) -> str:
    if "TRUE" in parts:
        return "TRUE"
    parts = list(dict.fromkeys(parts))
    return " OR ".join(f"({p})" if " AND " in p and len(parts) > 1 else p for p in parts)


def _both(a: str, b: str) -> str:
    if a == "TRUE":
        return b
    return f"({a}) AND {b}" if " OR " in a else f"{a} AND {b}"


def _statements(net: Network, boxes: set[str]) -> list[str]:
    feeds: dict[int, list[str]] = {0: ["TRUE"]}
    out: list[str] = []
    read: set[str] = set()
    for e in net.elements:
        power = _any(feeds.get(e.left, ["FALSE"]))
        if e.kind in ("NO", "NC"):
            read.add(e.name)
            name = f"{e.name}.Q" if e.name in boxes else e.name
            result = _both(power, name if e.kind == "NO" else f"NOT {name}")
        elif e.kind in ("COIL", "S", "R"):
            if e.name in read:
                raise LadderError(f"network {net.number} reads {e.name} and writes it: split it for the export")
            if e.kind == "COIL":
                wide = len(power) > 90
                out.append(f"{e.name} := " + (power.replace(" OR ", "\n    OR ") if wide else power) + ";")
            else:
                out.append(f"IF {power} THEN {e.name} := {'TRUE' if e.kind == 'S' else 'FALSE'}; END_IF;")
            result = power
        else:
            if e.kind == "CTU":
                reset = f", R := {e.reset}" if e.reset else ""
                out.append(f"{e.name}(CU := {power}{reset}, PV := {e.preset});")
            else:
                t = f"{e.preset // 1000}s" if e.preset % 1000 == 0 else f"{e.preset}ms"
                out.append(f"{e.name}(IN := {power}, PT := T#{t});")
            result = f"{e.name}.Q"
        feeds.setdefault(e.right, []).append(result)
    return out


def export(program: Program) -> str:
    """The same program as structured text, one block of statements for each network."""
    rows = [f"PROGRAM {program.name}"]
    for retain in (False, True):
        tags = [t for t in program.tags.values() if t.retain == retain]
        if tags:
            rows.append("VAR RETAIN" if retain else "VAR")
            rows += [
                f"    {t.name} AT {t.address} : BOOL;" + (f" (* {t.comment} *)" if t.comment else "") for t in tags
            ]
            rows.append("END_VAR")
    if program.boxes:
        rows += ["VAR", *(f"    {b.name} : {b.kind};" for b in program.boxes.values()), "END_VAR"]
    for net in program.networks:
        rows += [
            "",
            f"(* Network {net.number}{': ' + net.title if net.title else ''} *)",
            *_statements(net, set(program.boxes)),
        ]
    return "\n".join([*rows, "", "END_PROGRAM", ""])


# interpreter
# ------------------------------------------------------------------------------------------------------------
_TOKEN = re.compile(r"\s+|(T#\d+(?:ms|s|m))|(%[IQM]\d+\.\d+)|([A-Za-z_]\w*)|(\d+)|(:=|[();:,.])")


def _tokens(text: str) -> list[str]:
    text = re.sub(r"\(\*.*?\*\)|//[^\n]*", " ", text, flags=re.S)
    out, at = [], 0
    while at < len(text):
        m = _TOKEN.match(text, at)
        if not m:
            raise StError(f"unexpected character {text[at]!r}")
        at = m.end()
        if m[0].strip():
            out.append(m[0])
    return out


class StProgram:
    """Runs a structured text program scan by scan, with the same interface as Plc."""

    def __init__(self, text: str):
        self._t, self._i = _tokens(text), 0
        self.bits: dict[str, bool] = {}
        self.address: dict[str, str] = {}
        self.retain: set[str] = set()
        self.boxes: dict[str, dict] = {}
        self._need("PROGRAM")
        self.name = self._next()
        while self._peek() == "VAR":
            self._declarations()
        self._body = self._block("END_PROGRAM")
        self._need("END_PROGRAM")
        if self._i != len(self._t):
            raise StError("text after END_PROGRAM")
        self.inputs = [n for n, a in self.address.items() if a.startswith("%I")]
        self.outputs = [n for n, a in self.address.items() if a.startswith("%Q")]
        self._dt = 0

    def _peek(self) -> str:
        return self._t[self._i] if self._i < len(self._t) else ""

    def _next(self) -> str:
        self._i += 1
        return self._t[self._i - 1]

    def _need(self, *words: str) -> None:
        for w in words:
            got = self._next() if self._i < len(self._t) else "the end"
            if got != w:
                raise StError(f"expected {w}, found {got}")

    def _declarations(self) -> None:
        self._need("VAR")
        retain = self._peek() == "RETAIN"
        if retain:
            self._next()
        while self._peek() != "END_VAR":
            name = self._next()
            if name in self.bits or name in self.boxes:
                raise StError(f"{name} is declared twice")
            if self._peek() == "AT":
                self._next()
                self.address[name] = self._next()
            self._need(":")
            kind = self._next()
            if kind == "BOOL":
                self.bits[name] = False
                if retain:
                    self.retain.add(name)
            elif kind in ("TON", "TOF", "CTU"):
                self.boxes[name] = {"kind": kind, "Q": False, "n": 0, "was": False}
            else:
                raise StError(f"unknown type {kind}")
            self._need(";")
        self._need("END_VAR")

    def _block(self, *ends: str) -> list[Callable[[], None]]:
        out = []
        while self._peek() not in ends:
            if not self._peek():
                raise StError(f"expected {' or '.join(ends)}, found the end")
            out.append(self._statement())
        return out

    def _statement(self) -> Callable[[], None]:
        if self._peek() == "IF":
            return self._if()
        name = self._next()
        if name in self.boxes:
            return self._call(name)
        if name not in self.bits:
            raise StError(f"{name} is not declared")
        self._need(":=")
        value = self._or()
        self._need(";")

        def assign() -> None:
            self.bits[name] = value()

        return assign

    def _if(self) -> Callable[[], None]:
        branches, other = [], []
        self._next()
        while True:
            condition = self._or()
            self._need("THEN")
            branches.append((condition, self._block("ELSIF", "ELSE", "END_IF")))
            word = self._next()
            if word == "ELSIF":
                continue
            if word == "ELSE":
                other = self._block("END_IF")
                self._need("END_IF")
            break
        self._need(";")

        def run() -> None:
            chosen = next((block for condition, block in branches if condition()), other)
            for statement in chosen:
                statement()

        return run

    def _call(self, name: str) -> Callable[[], None]:
        box, given = self.boxes[name], {}
        self._need("(")
        while self._peek() != ")":
            key = self._next()
            self._need(":=")
            if key in ("IN", "CU", "R"):
                given[key] = self._or()
            elif key == "PT":
                given[key] = milliseconds(self._next().removeprefix("T#"))
            elif key == "PV":
                given[key] = int(self._next())
            else:
                raise StError(f"{name} has no input {key}")
            if self._peek() == ",":
                self._next()
        self._need(")", ";")
        kind = box["kind"]
        if set(given) - {"R"} != ({"CU", "PV"} if kind == "CTU" else {"IN", "PT"}):
            raise StError(f"wrong inputs of {name}")

        def on_delay() -> None:
            on = given["IN"]()
            box["n"] = min(given["PT"], box["n"] + self._dt) if on and box["was"] else 0
            box["Q"], box["was"] = on and box["n"] >= given["PT"], on

        def off_delay() -> None:
            on = given["IN"]()
            if on or not box["Q"] or box["was"]:
                box["n"] = 0
            else:
                box["n"] = min(given["PT"], box["n"] + self._dt)
            box["Q"], box["was"] = on or (box["Q"] and box["n"] < given["PT"]), on

        def count_up() -> None:
            on = given["CU"]()
            if "R" in given and given["R"]():
                box["n"] = 0
            elif on and not box["was"]:
                box["n"] += 1
            box["Q"], box["was"] = box["n"] >= given["PV"], on

        return {"TON": on_delay, "TOF": off_delay, "CTU": count_up}[kind]

    # expressions, from the weakest operator to the strongest
    def _chain(self, word: str, lower: Callable, join: Callable) -> Callable[[], bool]:
        value = lower()
        while self._peek() == word:
            self._next()
            value = join(value, lower())
        return value

    def _or(self) -> Callable[[], bool]:
        return self._chain("OR", self._xor, lambda a, b: lambda: a() | b())

    def _xor(self) -> Callable[[], bool]:
        return self._chain("XOR", self._and, lambda a, b: lambda: a() ^ b())

    def _and(self) -> Callable[[], bool]:
        return self._chain("AND", self._atom, lambda a, b: lambda: a() & b())

    def _atom(self) -> Callable[[], bool]:
        word = self._next()
        if word == "NOT":
            inner = self._atom()
            return lambda: not inner()
        if word == "(":
            inner = self._or()
            self._need(")")
            return inner
        if word in ("TRUE", "FALSE"):
            return lambda: word == "TRUE"
        if word in self.boxes:
            self._need(".", "Q")
            return lambda: self.boxes[word]["Q"]
        if word in self.bits:
            return lambda: self.bits[word]
        raise StError(f"{word} is not declared")

    def power_cycle(self) -> None:
        for name in self.bits:
            if name not in self.retain:
                self.bits[name] = False
        for box in self.boxes.values():
            box.update(Q=False, n=0, was=False)

    def scan(self, inputs: Mapping[str, bool], dt: int = 100) -> dict[str, bool]:
        self._dt = dt
        for name in self.inputs:
            self.bits[name] = bool(inputs.get(name, False))
        for s in self._body:
            s()
        return {name: self.bits[name] for name in self.outputs}
