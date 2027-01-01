from pathlib import Path

import pytest

from laddersim import LadderError, Plc, parse

HEAD = """PROGRAM t
INPUT a %I0.0
INPUT b %I0.1
INPUT c %I0.2
OUTPUT q %Q0.0
OUTPUT p %Q0.1
MEMORY m %M0.0
MEMORY keep %M0.1 RETAIN
"""


def plc(net: str) -> Plc:
    return Plc(parse(HEAD + "NETWORK 1:\n" + net))


def table(p: Plc, name: str = "q") -> list[int]:
    out = []
    for i in range(8):
        out.append(int(p.scan({"a": i & 4, "b": i & 2, "c": i & 1})[name]))
    return out


def test_series_and_negation():
    assert table(plc("|--[ a ]--[/b ]--[ c ]--( q )--|")) == [0, 0, 0, 0, 0, 1, 0, 0]


def test_branch_in_the_middle():
    p = plc("|--[ a ]--+--[ b ]--+--( q )--|\n|         +--[/c ]--+")
    assert table(p) == [int(a and (b or not c)) for a in (0, 1) for b in (0, 1) for c in (0, 1)]


def test_current_does_not_run_backwards_through_a_branch():
    # a feeds the first coil only: a real wire bridge would carry the current back through b to the second coil
    p = plc("|--[ a ]--+----------( q )--|\n|--[ c ]--+--[ b ]--( p )--|\n")
    assert table(p, "p") == [int((a or c) and b) for a in (0, 1) for b in (0, 1) for c in (0, 1)]


def test_motor_with_holding_contact_and_scan_order():
    p = plc("|--[ a ]--+--[/b ]--( q )--|\n|--[ q ]--+")
    assert [p.scan(x)["q"] for x in ({}, {"a": 1}, {}, {"b": 1}, {})] == [False, True, True, False, False]


def test_a_coil_is_seen_by_the_next_rung_in_the_same_scan_but_not_by_an_earlier_one():
    later = Plc(parse(HEAD + "NETWORK 1:\n|--[ a ]--( m )--|\nNETWORK 2:\n|--[ m ]--( q )--|"))
    earlier = Plc(parse(HEAD + "NETWORK 1:\n|--[ m ]--( q )--|\nNETWORK 2:\n|--[ a ]--( m )--|"))
    assert later.scan({"a": 1})["q"] and not earlier.scan({"a": 1})["q"] and earlier.scan({"a": 1})["q"]


def test_the_last_of_set_and_reset_wins():
    assert plc("|--[ a ]--(S q )--|\n|--[ b ]--(R q )--|").scan({"a": 1, "b": 1})["q"] is False
    assert plc("|--[ b ]--(R q )--|\n|--[ a ]--(S q )--|").scan({"a": 1, "b": 1})["q"] is True


def test_on_delay():
    p = plc("|--[ a ]--[TON T1 500ms ]--( q )--|")
    assert [p.scan({"a": 1})["q"] for _ in range(7)] == [False] * 5 + [True] * 2
    assert not p.scan({})["q"]
    assert not p.scan({"a": 1})["q"]


def test_off_delay():
    p = plc("|--[ a ]--[TOF T1 300ms ]--( q )--|")
    assert [p.scan({"a": x})["q"] for x in (0, 1, 0, 0, 0, 0, 0)] == [False, True, True, True, True, False, False]


def test_counter_counts_edges_and_resets():
    p = plc("|--[ a ]--[CTU C1 3 R=b ]--( q )--|")
    assert [p.scan({"a": x})["q"] for x in (1, 1, 0, 1, 0, 1, 0)] == [False] * 5 + [True, True]
    assert not p.scan({"b": 1})["q"]


def test_power_cut_forgets_everything_but_retained_tags():
    p = plc("|--[ a ]--+--(S m )--|\n|         +--(S keep )--|")
    p.scan({"a": 1})
    p.power_cycle()
    assert p.bits["keep"] and not p.bits["m"]


def test_drawing_marks_the_wires_with_current():
    p = plc("|--[ a ]--[ b ]--( q )--|")
    p.scan({"a": 1})
    assert p.draw(1) == "|==[ a ]==[ b ]--( q )--|"


@pytest.mark.parametrize(
    "net, message",
    [
        ("|--[ x ]--( q )--|", "x is not declared"),
        ("|--[ a ]--( b )--|", "cannot write b"),
        ("--[ a ]--( q )", "cannot read"),
        ("|--[ a ]  [ b ]--( q )--|", "left of b"),
        ("|--[ a b ]--( q )--|", "cannot read"),
        ("|--[ a ]~~( q )--|", "unexpected"),
        ("|--[ a ]--[TON T1 5h ]--( q )--|", "not a time"),
    ],
)
def test_mistakes_are_reported(net, message):
    with pytest.raises(LadderError, match=message):
        plc(net)


def test_programs_folder_is_complete():
    names = {p.stem for p in (Path(__file__).parents[1] / "programs").glob("*.lad")}
    assert {"motor_2025", "motor_set_reset_2025", "two_tanks_2025", "two_tanks_2026"} <= names
