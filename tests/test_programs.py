"""The programs of 2025 as they stand on the pictures, and the new one."""

import re
from itertools import product

import pytest

from laddersim import Plc, load
from laddersim.check import combinations, folder, one_tank, search, simulate, with_own_network_1
from laddersim.plant import BRIM, DEMAND, FULL, HALF, PUMP


def program(name):
    return load(folder() / f"{name}.lad")


def test_motor_is_an_or_not_an_and():
    p = Plc(program("motor_2025"))
    assert [p.scan({"start": a, "Tag_2": b})["silnik"] for a, b in product((0, 1), repeat=2)] == [
        False,
        True,
        True,
        True,
    ]


def test_in_the_second_motor_program_start_stops_the_motor():
    p = Plc(program("motor_set_reset_2025"))
    assert [p.scan(x)["Tag_7"] for x in ({"start": 1}, {"Tag_2": 1}, {}, {"start": 1}, {"start": 1, "Tag_2": 1})] == [
        False,
        True,
        True,
        False,
        True,
    ]


def test_network_of_2025_against_its_formula():
    p = Plc(program("two_tanks_2025"))
    for h1, f1, h2, f2 in product((False, True), repeat=4):
        wanted = (
            (h2 and h1 and not f1) or (not h2 and h1 and not f2) or (not h1 and h2 and not f1) or (not h1 and not h2)
        )
        assert p.scan({"Polowa1": h1, "Pelny1": f1, "Polowa2": h2, "Pelny2": f2})["Zbiornik2"] == wanted


def test_table_of_all_combinations():
    cases = combinations()
    wrong = [(c.half1, c.full1, c.half2, c.full2) for c in cases if c.verdict != "right"]
    assert wrong == [(0, 0, 0, 1), (0, 0, 1, 1), (0, 1, 0, 1), (1, 0, 1, 1)]
    assert sum(c.possible for c in cases) == 9
    assert not any(c.full2 and c.pump_2026 for c in cases)
    assert all(c.alarm_2026 for c in cases if not c.possible)
    assert not any(c.alarm_2026 for c in cases if c.possible)


def test_two_changed_contacts_repair_every_possible_combination():
    p = Plc(program("two_tanks_two_contacts"))
    for h1, f1, h2, f2 in product((False, True), repeat=4):
        if h1 >= f1 and h2 >= f2:
            out = p.scan({"Polowa1": h1, "Pelny1": f1, "Polowa2": h2, "Pelny2": f2})
            assert (out["Zbiornik1"], out["Zbiornik2"]) == (not f1, not f2)


def test_2025_overflows_with_working_sensors_and_is_right_when_both_tanks_fill_together():
    unequal, _ = simulate(program("two_tanks_2025_mirrored"), {"demand": (0.25, 0.10)}, 300)
    equal, _ = simulate(program("two_tanks_2025_mirrored"), {}, 300)
    assert unequal.overflow[1] is not None and unequal.overflow[1] < 120
    assert equal.overflow == (None, None) and equal.highest[1] < FULL + 0.2


def test_2025_overflows_even_if_the_missing_network_1_was_right():
    r, _ = simulate(with_own_network_1(), {"demand": (0.25, 0.10)}, 300)
    assert r.overflow[0] is None and 130 < r.overflow[1] < 137


@pytest.mark.parametrize("liar", ["Polowa1", "Pelny1", "Polowa2", "Pelny2", "Zrodlo"])
@pytest.mark.parametrize("says", [False, True])
@pytest.mark.parametrize("demand", [(0.0, 0.0), (0.25, 0.0), (0.1, 0.25)])
def test_2026_never_overflows_with_one_stuck_sensor(liar, says, demand):
    r, _ = simulate(program("two_tanks_2026"), {"lies": {liar: says}, "demand": demand}, 600)
    assert r.overflow == (None, None)


def test_2026_reports_a_pump_that_does_not_start_and_limits_the_dry_run():
    dead, _ = simulate(program("two_tanks_2026"), {"dead": {1}}, 200)
    dry, _ = simulate(program("two_tanks_2026"), {"empty": 30, "lies": {"Zrodlo": True}}, 300)
    assert dead.lamp == 80.0 and dead.highest[0] >= FULL
    assert dry.lamp == 80.0 and 2 * 45 < dry.dry <= 2 * 51


def test_2026_a_dead_half_sensor_leaves_the_tank_empty_without_an_alarm():
    """A known limit, kept as a test so that nobody forgets it."""
    r, _ = simulate(program("two_tanks_2026"), {"lies": {"Polowa2": True}}, 600)
    assert r.highest[1] == 0 and r.lamp is None


def test_times_fit_the_tank():
    """The 45 s and 80 s of the program are longer than an honest filling and shorter than the way to the brim."""
    slowest = PUMP - DEMAND
    assert (FULL - HALF) / slowest < 45 < (BRIM - HALF) / PUMP
    assert HALF / slowest < 80


def test_search_finds_the_overflow_and_proves_the_new_program_with_working_sensors():
    assert search(program("two_tanks_2025"), None).overflow_after == 101
    assert search(program("two_tanks_two_contacts"), None).overflow_after is None
    assert search(program("two_tanks_two_contacts"), "Pelny2").overflow_after == 101
    new = search(one_tank(program("two_tanks_2026")), None)
    assert new.overflow_after is None and new.highest < FULL + 1


def test_search_through_all_states_with_a_full_sensor_that_says_anything():
    r = search(one_tank(program("two_tanks_2026")), "Pelny2")
    assert r.overflow_after is None and r.highest < BRIM and r.states > 20_000


def test_the_two_tanks_have_the_same_networks_and_share_only_source_and_button():
    """So the search through all states has to look at one tank only."""
    nets = {n.number: "\n".join(n.lines) for n in program("two_tanks_2026").networks}
    for number in (2, 3, 4, 5):
        assert nets[number + 4] == re.sub(r"1(?=[ \]])", "2", nets[number])
        assert not re.search(r"(Polowa|Pelny|Nalewanie|Alarm)1", nets[number + 4])
