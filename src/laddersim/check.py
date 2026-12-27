"""What the report of 2025 did not check: all combinations of the sensors, faults, and a search through all states."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path

from .ladder import Program, load, parse
from .plant import BRIM, DEMAND, FULL, HALF, PUMP, Tanks
from .plc import Plc

SENSORS = ("Polowa1", "Pelny1", "Polowa2", "Pelny2")


def folder() -> Path:
    """The folder with the ladder programs: next to the package or in the current directory."""
    for p in (Path(__file__).resolve().parents[2] / "programs", Path("programs")):
        if p.is_dir():
            return p
    raise FileNotFoundError("the folder programs/ was not found, start the program in the repository")


# 1. all 16 combinations
# ---------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Case:
    half1: bool
    full1: bool
    half2: bool
    full2: bool
    possible: bool  # with working sensors
    wanted: str  # what pump 2 has to do: "run", "stop", "either"
    pump_2025: bool
    pump_2026: bool
    alarm_2026: bool

    @property
    def verdict(self) -> str:
        if self.wanted == "stop" and self.pump_2025:
            return "overflows"
        if self.wanted == "run" and not self.pump_2025:
            return "runs empty"
        return "right"


def held(program: Program, inputs: dict[str, bool], seconds: int = 2) -> dict[str, bool]:
    """Outputs when tank 2 was being filled and then the sensors show this combination for two seconds."""
    plc = Plc(program)
    plc.scan({"Zrodlo": True})
    out: dict[str, bool] = {}
    for _ in range(seconds * 10):
        out = plc.scan({**inputs, "Zrodlo": True})
    return out


def combinations() -> list[Case]:
    """Pump 2 of both programs for every combination of the four sensors."""
    old, new, out = load(folder() / "two_tanks_2025.lad"), load(folder() / "two_tanks_2026.lad"), []
    for h1, f1, h2, f2 in product((False, True), repeat=4):
        inputs = dict(zip(SENSORS, (h1, f1, h2, f2), strict=True))
        wanted = "stop" if f2 else "either" if h2 else "run"
        after = held(new, inputs)
        out.append(
            Case(
                h1,
                f1,
                h2,
                f2,
                h1 >= f1 and h2 >= f2,
                wanted,
                held(old, inputs)["Zbiornik2"],
                after["Zbiornik2"],
                after["Awaria"],
            )
        )
    return out


# 2. faults
# ----------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Result:
    fault: str
    program: str
    highest: tuple[float, float]  # percent, for each tank
    overflow: tuple[float | None, float | None]  # second in which the water reached the brim
    spilled: tuple[float, float]  # percent of a tank
    final: tuple[float, float]  # percent, level at the end
    dry: float  # seconds in which a pump ran without water
    starts: tuple[int, int]  # of pump 1 and pump 2
    lamps: dict[str, float]  # lamp -> second in which it came on for the first time


LAMPS = ("Awaria", "BrakWody", "Sprawdz")
ALL_RIGHT = "nothing is broken"
# demand: outflow of the tanks, lies: what a sensor says instead of the truth, dead and welded: pumps (0 or 1),
# empty: second at which the source runs empty, cut: second of a power cut of the controller
FAULTS: list[tuple[str, dict]] = [
    (f"{ALL_RIGHT}, both tanks lose water equally fast", {}),
    (f"{ALL_RIGHT}, tank 1 loses more than tank 2", {"demand": (0.25, 0.10)}),
    (f"{ALL_RIGHT}, tank 2 loses more than tank 1", {"demand": (0.10, 0.25)}),
    *(
        (f"{sensor} always says {'yes' if says else 'no'}", {"lies": {sensor: says}})
        for sensor in SENSORS
        for says in (False, True)
    ),
    ("pump 1 does not start", {"dead": {0}}),
    ("pump 2 does not start", {"dead": {1}}),
    ("the source runs empty", {"empty": 30}),
    ("the source runs empty, its sensor says yes", {"empty": 30, "lies": {"Zrodlo": True}}),
    ("power cut of the controller", {"cut": 60}),
    ("contactor of pump 2 does not open", {"welded": {1}}),
]
PROGRAMS = {"2025": "two_tanks_2025_mirrored", "two contacts": "two_tanks_two_contacts", "2026": "two_tanks_2026"}


def simulate(program: Program, setup: dict, seconds: int = 1800, dt: int = 100) -> tuple[Result, list[tuple]]:
    """From two empty tanks. Returns the result and a trace with one row per second."""
    tanks = Tanks(
        demand=setup.get("demand", (0.15, 0.15)),
        dead=set(setup.get("dead", ())),
        welded=set(setup.get("welded", ())),
        lies=dict(setup.get("lies", {})),
    )
    plc, trace, before = Plc(program), [], (False, False)
    highest, overflow, starts, lamps = [0.0, 0.0], [None, None], [0, 0], {}
    for k in range(seconds * 1000 // dt):
        now = k * dt / 1000
        if now == setup.get("empty"):
            tanks.source = False
        if now == setup.get("cut"):
            plc.power_cycle()
        out = plc.scan(tanks.sensors(), dt)
        pumps = (out["Zbiornik1"], out["Zbiornik2"])
        for i in (0, 1):
            starts[i] += pumps[i] and not before[i]
        before = pumps
        for name in LAMPS:
            if out.get(name):
                lamps.setdefault(name, now)
        if k % (1000 // dt) == 0:
            trace.append((now, *tanks.level, *pumps, out.get("Awaria", False), *tanks.spilled))
        tanks.step(out, dt / 1000)
        for i in (0, 1):
            highest[i] = max(highest[i], tanks.level[i])
            if overflow[i] is None and tanks.spilled[i] > 1e-6:
                overflow[i] = round(tanks.time, 1)

    def two(values: list[float]) -> tuple[float, float]:
        return round(values[0], 1), round(values[1], 1)

    result = Result(
        fault="",
        program=program.name,
        highest=two(highest),
        overflow=(overflow[0], overflow[1]),
        spilled=two(tanks.spilled),
        final=two(tanks.level),
        dry=round(sum(tanks.dry), 1),
        starts=(starts[0], starts[1]),
        lamps=lamps,
    )
    return result, trace


def faults(seconds: int = 1800) -> list[Result]:
    programs = {label: load(folder() / f"{file}.lad") for label, file in PROGRAMS.items()}
    return [
        replace(simulate(program, setup, seconds)[0], fault=name, program=label)
        for name, setup in FAULTS
        for label, program in programs.items()
    ]


def with_own_network_1() -> Program:
    """Network 2 of 2025 next to a network 1 without any mistake, in case the missing one was right."""
    text = (folder() / "two_tanks_2025.lad").read_text(encoding="utf-8")
    network_1 = "OUTPUT Zbiornik1 %Q0.0\nNETWORK 1:\n|--[/Pelny1 ]--( Zbiornik1 )--|\nNETWORK 2:"
    return parse(text.replace("NETWORK 2:", network_1))


def level_when_asked_to_look(demand: float) -> float:
    """The half sensor of tank 2 sticks at 1 in a full tank. How much water is left when the lamp Sprawdz comes on?"""
    plc = Plc(load(folder() / "two_tanks_2026.lad"))
    tanks = Tanks(demand=(0.0, demand), lies={"Polowa2": lambda t: t * (PUMP - demand) >= HALF})
    while not plc.scan(tanks.sensors(), 100)["Sprawdz"]:
        tanks.step({name: plc.bits[name] for name in ("Zbiornik1", "Zbiornik2")}, 0.1)
    return round(tanks.level[1], 1)


# 3. every state
# ------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Search:
    liar: str
    states: int
    steps: int
    highest: float
    overflow_after: int | None  # seconds of the shortest way to the brim


def search(program: Program, liar: str | None, tank: int = 2, limit: int = 2_000_000) -> Search:
    """All states that the controller and one tank can reach, whatever the sensor `liar` says from second to second.

    In every second the outflow is 0 or the largest one, the button that clears the alarms is pressed or not, and the
    liar says yes or no. The other tank may be full or empty in every second. One step is one scan of one second.
    """
    plc, unit = Plc(program), PUMP / 4  # levels are counted in quarters of a percent
    half, full, brim, up, down = (round(x / unit) for x in (HALF, FULL, BRIM, PUMP, DEMAND))
    mine, other = f"Polowa{tank}", 3 - tank
    has_button, liars = "Kasuj" in program.tags, ((False, True) if liar else (False,))
    buttons = (False, True) if has_button else (False,)
    start = (0, plc.state())
    seen, todo, steps, highest = {start}, deque([(start, 0)]), 0, 0
    while todo:
        (level, memory), t = todo.popleft()
        truth = {mine: level >= half, f"Pelny{tank}": level >= full, "Zrodlo": True}
        for lie, button, filled in product(liars, buttons, (False, True)):
            inputs = {**truth, f"Polowa{other}": filled, f"Pelny{other}": filled, "Kasuj": button}
            if liar:
                inputs[liar] = lie
            plc.set_state(memory)
            on = plc.scan(inputs, 1000)[f"Zbiornik{tank}"]
            after = plc.state()
            for outflow in (0, down):
                steps += 1
                new = max(0, level + up * on - outflow)
                highest = max(highest, new)
                if new > brim:
                    return Search(liar or "none", len(seen), steps, new * unit, t + 1)
                state = (new, after)
                if state in seen:
                    continue
                seen.add(state)
                if len(seen) > limit:
                    raise RuntimeError("too many states")
                todo.append((state, t + 1))
    return Search(liar or "none", len(seen), steps, highest * unit, None)


def one_tank(program: Program) -> Program:
    """The program of 2026 without the networks of tank 1 and without the lamp for waiting, which no pump reads.

    So the search has to go through one tank only.
    """
    text = [f"{t.kind} {t.name} {t.address} {'RETAIN' if t.retain else ''}" for t in program.tags.values()]
    for n in program.networks:
        if not n.title.startswith(("tank 1", "waiting")):
            text += [f"NETWORK {n.number}: {n.title}", *n.lines]
    return parse("\n".join(text))
