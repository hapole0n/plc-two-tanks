"""Charts of the README: levels over time and the table of all faults. python tools/charts.py"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "style"))

from wykres import GOLD, GRAY, GREEN, NAVY, RED, TEAL, okno, plt

from laddersim.check import FAULTS, PROGRAMS, faults, folder, simulate
from laddersim.ladder import load

ASSETS = Path(__file__).resolve().parents[1] / "docs" / "assets"


def levels() -> None:
    names = ["nothing is broken, tank 1 loses more than tank 2", "Pelny1 always says no"]
    titles = ["All sensors work, tank 1 loses more water", "Sensor Pelny1 is stuck at 0"]
    fig, axes = plt.subplots(2, 2, figsize=(9.6, 5.4), sharex=True, sharey=True)
    for row, (name, title) in enumerate(zip(names, titles, strict=True)):
        for col, label in enumerate(("2025", "2026")):
            result, trace = simulate(load(folder() / f"{PROGRAMS[label]}.lad"), dict(FAULTS)[name], 420)
            t, one, two, pump1, pump2, alarm, *_ = zip(*trace, strict=True)
            ax = axes[row][col]
            ax.axhspan(100, 108, color=RED, alpha=0.18, lw=0)
            for mark, text in ((50, "half"), (80, "full"), (100, "brim")):
                ax.axhline(mark, color=GRAY, lw=0.8, ls="--")
                ax.text(418, mark + 1, text, ha="right", va="bottom", color="#505050", fontsize=9)
            ax.plot(t, one, color=TEAL, label="tank 1")
            ax.plot(t, two, color=NAVY, label="tank 2")
            for level, on, color in ((-7, pump1, TEAL), (-14, pump2, NAVY)):
                ax.fill_between(t, level, level + 5, where=on, color=color, lw=0, step="post")
            if any(alarm):
                start = t[alarm.index(True)]
                ax.axvline(start, color=GOLD, lw=2.5)
                ax.text(start + 6, 20, f"alarm\n{start:.0f} s", color="#7a5200", fontsize=10, va="center")
            over = result.overflow[1]
            if over:
                ax.annotate(
                    f"over the brim, {over:.0f} s",
                    (over, 100),
                    (over + 40, 88),
                    color=RED,
                    fontsize=10,
                    fontweight="bold",
                    arrowprops={"arrowstyle": "->", "color": RED},
                )
            ax.set_title(f"{label}: {title}", fontsize=10.5)
            ax.set(xlim=(0, 420), ylim=(-16, 108), yticks=[0, 50, 80, 100])
    axes[0][0].legend(loc="lower right", fontsize=9, bbox_to_anchor=(1, 0.13))
    for ax in axes[1]:
        ax.set_xlabel("seconds, the bars below zero show the pumps")
    for ax in axes[:, 0]:
        ax.set_ylabel("level, %")
    okno(fig, ASSETS / "levels.png", "levels.csv", "wave", status=["two programs, two situations"])


def table() -> None:
    runs = faults()
    rows = [name for name, _ in FAULTS]
    fig, ax = plt.subplots(figsize=(9.6, 7.2))
    ax.set_axis_off()
    ax.set(xlim=(0, 10), ylim=(len(rows) + 0.1, -1.1))
    for k, label in enumerate(("2025, network 1 assumed", "two contacts changed", "2026")):
        ax.text(4.75 + 2.1 * k, -0.45, label, ha="center", va="center", fontsize=11, fontweight="bold")
    for r, name in enumerate(rows):
        ax.text(0.02, r + 0.5, name, va="center", fontsize=9.5)
        for k, label in enumerate(PROGRAMS):
            x = next(x for x in runs if x.fault == name and x.program == label)
            over = [i + 1 for i in (0, 1) if x.overflow[i] is not None]
            empty = [i + 1 for i in (0, 1) if x.final[i] == 0]
            lamp = f", lamp {min(x.lamps.values()):.0f} s" if x.lamps else ""
            if over:
                text, color = f"tank {over[0]} overflows", RED
            elif x.dry > 1000:
                text, color = "pumps run dry", RED
            elif empty:
                text, color = f"tank{'s' if len(empty) > 1 else ''} {' and '.join(map(str, empty))} empty", GOLD
            else:
                text, color = "right", GREEN
            ax.add_patch(plt.Rectangle((3.75 + 2.1 * k, r + 0.07), 2.02, 0.86, color=color, lw=0))
            ax.text(
                4.76 + 2.1 * k,
                r + 0.5,
                text + lamp,
                ha="center",
                va="center",
                fontsize=9,
                color="black" if color == GOLD else "white",
                fontweight="bold",
            )
    okno(
        fig,
        ASSETS / "faults.png",
        "half an hour with every fault",
        "warning",
        status=["17 situations, 3 programs", "laddersim faults"],
    )


if __name__ == "__main__":
    levels()
    table()
