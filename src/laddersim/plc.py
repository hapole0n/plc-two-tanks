"""The scan cycle: read all inputs, run the networks from the first to the last, write all outputs."""

from __future__ import annotations

from collections.abc import Mapping

from .ladder import Program


class Plc:
    """A controller with one ladder program.

    Inputs are copied once at the beginning of a scan, outputs are handed over at its end. Between the two the program
    sees only
    its own process image. Time is counted in whole milliseconds and moves by `dt` from one scan to the next.
    """

    def __init__(self, program: Program):
        self.program = program
        self.outputs = program.names("OUTPUT")
        self.inputs = program.names("INPUT")
        self.bits = dict.fromkeys(program.tags, False)
        self.q = dict.fromkeys(program.boxes, False)
        self.elapsed = dict.fromkeys(program.boxes, 0)
        self.was = dict.fromkeys(program.boxes, False)
        self.live: list[dict[int, bool]] = [{} for _ in program.networks]
        self._boxes = set(program.boxes)
        self._read = set(self.inputs)

    def power_cycle(self) -> None:
        """Power off and on. Everything is forgotten except the tags marked RETAIN."""
        for name, tag in self.program.tags.items():
            if not tag.retain:
                self.bits[name] = False
        for name in self._boxes:
            self.q[name] = self.was[name] = False
            self.elapsed[name] = 0

    def scan(self, inputs: Mapping[str, bool], dt: int = 100) -> dict[str, bool]:
        bits, q = self.bits, self.q
        for name in self.inputs:
            bits[name] = bool(inputs.get(name, False))
        for i, net in enumerate(self.program.networks):
            live = {0: True}
            for e in net.elements:
                on = live.get(e.left, False)
                kind = e.kind
                if kind == "NO":
                    on = on and (q[e.name] if e.name in self._boxes else bits[e.name])
                elif kind == "NC":
                    on = on and not (q[e.name] if e.name in self._boxes else bits[e.name])
                elif kind == "COIL":
                    bits[e.name] = on
                elif kind == "S":
                    if on:
                        bits[e.name] = True
                elif kind == "R":
                    if on:
                        bits[e.name] = False
                else:
                    on = self._box(e, on, dt)
                if on:
                    live[e.right] = True
            self.live[i] = live
        return {name: bits[name] for name in self.outputs}

    def _box(self, e, on: bool, dt: int) -> bool:
        n = e.name
        if e.kind == "TON":
            self.elapsed[n] = min(e.preset, self.elapsed[n] + dt) if on and self.was[n] else 0
            self.q[n] = on and self.elapsed[n] >= e.preset
        elif e.kind == "TOF":
            self.elapsed[n] = 0 if on else min(e.preset, self.elapsed[n] + dt) if self.q[n] and not self.was[n] else 0
            self.q[n] = on or (self.q[n] and self.elapsed[n] < e.preset)
        else:
            if e.reset and self.bits[e.reset]:
                self.elapsed[n] = 0
            elif on and not self.was[n]:
                self.elapsed[n] += 1
            self.q[n] = self.elapsed[n] >= e.preset
        self.was[n] = on
        return self.q[n]

    # the memory as a value, for the search through all states
    # ----------------------------------------------------------
    def state(self) -> tuple:
        """Everything that the next scan depends on. The inputs are read again anyway, so they do not count."""
        return (
            tuple(b and n not in self._read for n, b in self.bits.items()),
            tuple(self.q.values()),
            tuple(self.elapsed.values()),
            tuple(self.was.values()),
        )

    def set_state(self, state: tuple) -> None:
        for store, values in zip((self.bits, self.q, self.elapsed, self.was), state, strict=True):
            store.update(zip(store, values, strict=True))

    def draw(self, number: int) -> str:
        """The network as text after the last scan: '=' where the current runs."""
        i = next(i for i, n in enumerate(self.program.networks) if n.number == number)
        net, live = self.program.networks[i], self.live[i]
        rows = [list(x) for x in net.lines]
        for (r, c), wire in net.wires.items():
            if live.get(wire) and rows[r][c] == "-":
                rows[r][c] = "="
        return "\n".join("".join(r) for r in rows)
