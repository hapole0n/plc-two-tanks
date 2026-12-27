"""Command line: laddersim show | table | faults | prove | export | results."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, replace
from pathlib import Path

from .check import (
    FAULTS,
    PROGRAMS,
    combinations,
    faults,
    folder,
    level_when_asked_to_look,
    one_tank,
    search,
    simulate,
    with_own_network_1,
)
from .ladder import Program, load
from .plc import Plc
from .st import export


def _program(name: str) -> Program:
    path = Path(name)
    return load(path if path.exists() else folder() / f"{path.stem}.lad")


def show(args: argparse.Namespace) -> None:
    program = _program(args.program)
    unknown = [n for n in args.on if n not in program.names("INPUT")]
    if unknown:
        sys.exit(f"{program.name} has no input {', '.join(unknown)}. Inputs: {', '.join(program.names('INPUT'))}")
    plc = Plc(program)
    out: dict[str, bool] = {}
    for _ in range(max(1, round(args.seconds * 10))):
        out = plc.scan(dict.fromkeys(args.on, True))
    for net in program.networks:
        print(f"\nNetwork {net.number}: {net.title}\n{plc.draw(net.number)}")
    print("\n" + "  ".join(f"{k}={int(v)}" for k, v in out.items()))


def table(_: argparse.Namespace) -> None:
    print("half1 full1 half2 full2 | possible | wanted  | 2025 | verdict    | 2026")
    for c in combinations():
        new = ("on" if c.pump_2026 else "off") + (" + alarm" if c.alarm_2026 else "")
        print(
            f"{c.half1:5d} {c.full1:5d} {c.half2:5d} {c.full2:5d} | {'yes' if c.possible else 'no':8} | {c.wanted:7} | "
            f"{'on' if c.pump_2025 else 'off':4} | {c.verdict:10} | {new}"
        )


def print_faults(args: argparse.Namespace) -> None:
    last = ""
    for r in faults(args.seconds):
        if r.fault != last:
            print(f"\n{r.fault}")
            last = r.fault
        spill = [f"tank {i + 1} overflows after {t:.0f} s" for i, t in enumerate(r.overflow) if t is not None]
        lamp = ", ".join(f"{name} after {t:.0f} s" for name, t in r.lamps.items()) or "no lamp"
        print(
            f"  {r.program:12} highest {r.highest[0]:5.1f} {r.highest[1]:5.1f}  end "
            f"{r.final[0]:5.1f} {r.final[1]:5.1f}  "
            f"starts {r.starts[0]:4d} {r.starts[1]:4d}  dry {r.dry:6.1f} s  {lamp}  {', '.join(spill)}"
        )


def searches() -> list[dict]:
    old, fixed, new = (
        load(folder() / f"{n}.lad") for n in ("two_tanks_2025", "two_tanks_two_contacts", "two_tanks_2026")
    )
    out = []
    for label, program, liars in (
        ("2025", old, (None,)),
        ("two contacts", fixed, (None, "Polowa2", "Pelny2")),
        ("2026", one_tank(new), (None, "Polowa2", "Pelny2", "Zrodlo")),
    ):
        for liar in liars:
            r = asdict(search(program, liar))
            out.append({"program": label, **r})
            end = "never over the brim" if r["overflow_after"] is None else f"overflows after {r['overflow_after']} s"
            print(
                f"{label:12} lying sensor {r['liar']:8} {r['states']:6d} states {r['steps']:7d} steps  "
                f"highest {r['highest']:.2f} %  {end}",
                flush=True,
            )
    return out


def prove(_: argparse.Namespace) -> None:
    searches()


def export_all(args: argparse.Namespace) -> None:
    for name in args.programs or [p.stem for p in sorted(folder().glob("*.lad"))]:
        text, target = export(_program(name)), args.out / f"{Path(name).stem}.st"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
        print(target)


def results(args: argparse.Namespace) -> None:
    cases = combinations()
    runs = [asdict(r) for r in faults()]
    stuck = dict(FAULTS)["Pelny1 always says no"]
    data = {
        "combinations": [{**asdict(c), "verdict": c.verdict} for c in cases],
        "own_full_mark_ignored": sum(c.full2 and c.pump_2025 for c in cases),
        "faults_half_an_hour": runs,
        "network_1_without_a_mistake": [
            asdict(replace(simulate(with_own_network_1(), setup)[0], fault=name)) for name, setup in FAULTS[:3]
        ],
        "half_sensor_sticks_in_a_full_tank": [
            {"outflow": d, "level_when_the_lamp_comes_on": level_when_asked_to_look(d)}
            for d in (0.10, 0.15, 0.20, 0.25)
        ],
        "search": searches(),
        "minute_of_the_film": {
            k: simulate(load(folder() / f"{f}.lad"), stuck, 200)[1][::20] for k, f in PROGRAMS.items()
        },
    }
    args.out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(args.out)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="laddersim", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("show", help="draw a program, '=' is a wire with current")
    s.add_argument("program", help="a .lad file or a name from programs/")
    s.add_argument("on", nargs="*", help="inputs that are 1")
    s.add_argument("--seconds", type=float, default=0.1, help="how long the inputs are held")
    s.set_defaults(run=show)
    sub.add_parser("table", help="pump 2 for all 16 combinations of the sensors").set_defaults(run=table)
    s = sub.add_parser("faults", help="half an hour with every fault and three programs")
    s.add_argument("--seconds", type=int, default=1800)
    s.set_defaults(run=print_faults)
    sub.add_parser("prove", help="search through all states with a sensor that says anything").set_defaults(run=prove)
    s = sub.add_parser("export", help="write the programs as structured text")
    s.add_argument("programs", nargs="*")
    s.add_argument("--out", type=Path, default=Path("st/exported"))
    s.set_defaults(run=export_all)
    s = sub.add_parser("results", help="write results.json")
    s.add_argument("--out", type=Path, default=Path("results.json"))
    s.set_defaults(run=results)
    args = p.parse_args(argv)
    args.run(args)
