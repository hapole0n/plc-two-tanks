"""The process: two tanks, two pumps, one source, four level sensors, and what can break."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

HALF, FULL, BRIM = 50.0, 80.0, 100.0  # marks in percent of the height of a tank
PUMP = 1.0  # a running pump lifts the level by 1 percent in a second
DEMAND = 0.25  # the largest outflow, percent in a second

Fault = bool | Callable[[float], bool]


@dataclass
class Tanks:
    """Levels in percent of the height. `spilled` counts what went over the brim, in percent of one tank."""

    demand: tuple[float, float] = (0.0, 0.0)
    level: list[float] = field(default_factory=lambda: [0.0, 0.0])
    spilled: list[float] = field(default_factory=lambda: [0.0, 0.0])
    dry: list[float] = field(default_factory=lambda: [0.0, 0.0])  # seconds in which a pump ran without water
    source: bool = True
    dead: set[int] = field(default_factory=set)  # pumps that do not start
    welded: set[int] = field(default_factory=set)  # pumps whose contactor does not open any more
    lies: dict[str, Fault] = field(default_factory=dict)  # sensor -> what it says instead of the truth
    time: float = 0.0

    def truth(self) -> dict[str, bool]:
        a, b = self.level
        return {
            "Polowa1": a >= HALF,
            "Pelny1": a >= FULL,
            "Polowa2": b >= HALF,
            "Pelny2": b >= FULL,
            "Zrodlo": self.source,
        }

    def sensors(self) -> dict[str, bool]:
        said = self.truth()
        for name, lie in self.lies.items():
            said[name] = lie(self.time) if callable(lie) else lie
        return said

    def step(self, commands: dict[str, bool], dt: float) -> None:
        for i in (0, 1):
            on = (commands.get(f"Zbiornik{i + 1}", False) and i not in self.dead) or i in self.welded
            if on and not self.source:
                self.dry[i] += dt
            level = self.level[i] + dt * (PUMP * (on and self.source) - (self.demand[i] if self.level[i] > 0 else 0.0))
            self.spilled[i] += max(0.0, level - BRIM)
            self.level[i] = min(BRIM, max(0.0, level))
        self.time += dt
