"""Structured text against the ladder version: every output of every scan."""

import random
from itertools import product
from pathlib import Path

import pytest

from laddersim import Plc, StProgram, export, load, parse
from laddersim.st import StError

ROOT = Path(__file__).parents[1]
PROGRAMS = sorted((ROOT / "programs").glob("*.lad"))


def compare(ladder: Plc, st: StProgram, seed: int, scans: int = 4000) -> int:
    """Random inputs that change rarely, scans of different length, now and then a power cut. Returns the number of
    changes.
    """
    rng, inputs, last, changes = random.Random(seed), dict.fromkeys(ladder.inputs, False), None, 0
    for k in range(scans):
        for name in inputs:
            if rng.random() < 0.04:
                inputs[name] = not inputs[name]
        if rng.random() < 0.002:
            ladder.power_cycle()
            st.power_cycle()
        dt = rng.choice((20, 100, 1000, 5000))
        out = ladder.scan(inputs, dt)
        assert st.scan(inputs, dt) == out, (k, inputs)
        changes += out != last
        last = dict(out)
    return changes


@pytest.mark.parametrize("path", PROGRAMS, ids=lambda p: p.stem)
def test_exported_file_is_current_and_behaves_the_same(path):
    text = (ROOT / "st" / "exported" / f"{path.stem}.st").read_text(encoding="utf-8")
    assert text == export(load(path))
    assert compare(Plc(load(path)), StProgram(text), seed=1) > 50


@pytest.mark.parametrize("seed", range(5))
def test_separate_version_of_the_new_program_behaves_the_same(seed):
    st = StProgram((ROOT / "st" / "two_tanks_2026.st").read_text(encoding="utf-8"))
    assert compare(Plc(load(ROOT / "programs" / "two_tanks_2026.lad")), st, seed) > 100


def test_a_changed_time_is_noticed():
    text = (ROOT / "st" / "two_tanks_2026.st").read_text(encoding="utf-8").replace("T#45s", "T#46s")
    with pytest.raises(AssertionError):
        for seed in range(5):
            compare(Plc(load(ROOT / "programs" / "two_tanks_2026.lad")), StProgram(text), seed)


def test_timers_and_counters_in_the_export():
    p = parse(
        "PROGRAM t\nINPUT a %I0.0\nINPUT b %I0.1\nOUTPUT q %Q0.0\nOUTPUT p %Q0.1\nNETWORK 1:\n"
        "|--[ a ]--[TOF T1 700ms ]--( q )--|\nNETWORK 2:\n|--[ a ]--[CTU C1 3 R=b ]--( p )--|"
    )
    assert compare(Plc(p), StProgram(export(p)), seed=3) > 50


def test_operators():
    st = StProgram(
        "PROGRAM t VAR a AT %I0.0 : BOOL; b AT %I0.1 : BOOL; q AT %Q0.0 : BOOL; END_VAR\n"
        "IF a AND NOT b THEN q := TRUE; ELSIF b THEN q := a XOR b; ELSE q := FALSE OR (a AND b); END_IF; END_PROGRAM"
    )
    assert [st.scan({"a": a, "b": b})["q"] for a, b in product((0, 1), repeat=2)] == [False, True, True, False]


@pytest.mark.parametrize("body", ["x := TRUE;", "q := TRUE", "IF q THEN q := FALSE;", "q = TRUE;", "q := T1.Q;"])
def test_mistakes(body):
    with pytest.raises(StError):
        StProgram(f"PROGRAM t VAR q AT %Q0.0 : BOOL; END_VAR {body} END_PROGRAM")
