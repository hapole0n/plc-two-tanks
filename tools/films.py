"""Films of the README, drawn from the simulation. python tools/films.py [banner stuck cycle] [--mp4 FOLDER]"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import scene
from okna import NAVY, Box
from ostre import Ostry, zapisz
from PIL import Image, ImageDraw

from laddersim.check import folder
from laddersim.ladder import load
from laddersim.plant import Tanks
from laddersim.plc import Plc

ASSETS = Path(__file__).resolve().parents[1] / "docs" / "assets"


class Run:
    """One program and one pair of tanks, moved on to any second."""

    def __init__(self, name: str, **setup):
        self.plc, self.tanks, self.k, self.out = Plc(load(folder() / f"{name}.lad")), Tanks(**setup), 0, {}

    def until(self, second: float, empty: float = 1e9) -> None:
        while self.k < round(second * 10):
            self.tanks.source = self.k < empty * 10
            self.out = self.plc.scan(self.tanks.sensors(), 100)
            self.tanks.step(self.out, 0.1)
            self.k += 1

    def picture(self, size, frame, **ex) -> Image.Image:
        pumps = [self.out.get("Zbiornik1", False), self.out["Zbiornik2"]]
        return scene.tanks(
            size,
            self.tanks.level,
            pumps,
            self.tanks.sensors(),
            self.tanks.truth(),
            self.tanks.spilled,
            frame,
            source=self.tanks.source,
            **ex,
        )

    def network(self, area, numbers, phase, pad=(4, 4), **ex) -> Image.Image:
        im = Image.new("RGB", area, scene.PAPER)
        scene.ladder(
            ImageDraw.Draw(im),
            self.plc,
            numbers,
            (pad[0], pad[1], area[0] - 2 * pad[0], area[1] - 2 * pad[1]),
            phase,
            **ex,
        )
        return im


def banner() -> tuple[list, list[int]]:
    run, frames = Run("two_tanks_2025_mirrored", demand=(0.25, 0.10)), []
    n = 104
    for f in range(n):
        run.until(22 + f * 1.25)
        full, over = run.tanks.truth()["Pelny2"], run.tanks.spilled[1] > 0
        s = Ostry(840, 280)
        c = s.window(
            8, 8, 216, 238, "plc-two-tanks", "term", menu=["File", "View", "Help"], status="ladder logic, 2025 and 2026"
        )
        s.text(c.x + 8, c.y + 5, "Two tanks", "h1", NAVY)
        s.lines(
            c.x + 9,
            c.y + 50,
            [
                "It worked in class.",
                "One wrong contact in",
                "two rungs, and tank 2",
                "overflows while every",
                "sensor tells the truth.",
            ],
            "lead",
            step=20,
        )
        told = "Pelny2 = 1, the network asks Pelny1" if full else "green: current flows"
        c = s.window(230, 8, 330, 238, "Network 2, pump of tank 2", "scope", active=full, status=told)
        b = Box(c.x + 1, c.y + 1, c.w - 2, c.h - 2)
        s.foto(b, run.network((2 * b.w, 2 * b.h), [2], f * 6, mark=("Pelny1",) if full else (), marked_text="Pelny2 ?"))
        told = "over the brim" if over else "tank 2 is full" if full else "Polowa: half, Pelny: full"
        c = s.window(566, 8, 268, 238, f"Tanks, {run.k // 10} s", "wave", status=told)
        b = Box(c.x + 1, c.y + 1, c.w - 2, c.h - 2)
        s.foto(b, run.picture((2 * b.w, 2 * b.h), f, letter=22))
        s.taskbar(
            [("term", "plc-two-tanks"), ("scope", "Network 2"), ("wave", "Tanks")],
            clock=f"{run.k // 600:02d}:{run.k // 10 % 60:02d}",
            active=2 if over else 1,
        )
        frames.append(s.gotowa())
    return frames, [100] * (n - 1) + [2200]


def stuck() -> tuple[list, list[int]]:
    lie = {"Pelny1": False}
    old, new, frames, n = Run("two_tanks_2025_mirrored", lies=dict(lie)), Run("two_tanks_2026", lies=dict(lie)), [], 100
    for f in range(n):
        second = 30 + f * 1.0
        s = Ostry(840, 520)
        for x, run, title in ((6, old, "2025"), (423, new, "2026")):
            run.until(second)
            alarm, over = run.out.get("Awaria", False), max(run.tanks.spilled) > 0
            told = (
                "tank 2 overflows, no alarm"
                if over
                else "alarm: pump 1 ran 45 s above half and never saw full"
                if alarm
                else ("the sensor Pelny1 is stuck at 0")
            )
            c = s.window(
                x,
                6,
                411,
                508,
                f"Program of {title}, {run.k // 10} s",
                "warning" if over or alarm else "wave",
                active=True,
                status=told,
            )
            b = Box(c.x + 1, c.y + 1, c.w - 2, 244)
            s.foto(b, run.picture((2 * b.w, 2 * b.h), f, letter=26, stopped=("ALARM" if alarm else "", "")))
            b = Box(c.x + 1, b.b + 3, c.w - 2, c.b - b.b - 4)
            numbers = [2] if run is old else [3, 5]
            s.foto(b, run.network((2 * b.w, 2 * b.h), numbers, f * 6, size=22))
        frames.append(s.gotowa())
    return frames, [100] * (n - 1) + [2500]


def cycle() -> tuple[list, list[int]]:
    run, frames, n = Run("two_tanks_2026", demand=(0.25, 0.25)), [], 110
    for f in range(n):
        run.until(4 + f * 2.75, empty=262)
        out = run.out
        told = (
            "the source is empty: the pump stops at once"
            if out["BrakWody"]
            else "filling"
            if out["Zbiornik1"]
            else "no pump, the water is used"
        )
        s = Ostry(840, 500)
        c = s.window(6, 6, 560, 488, "two_tanks_2026.lad, networks 2 to 5: tank 1", "term", status=told)
        b = Box(c.x + 1, c.y + 1, c.w - 2, c.h - 2)
        s.foto(b, run.network((2 * b.w, 2 * b.h), [2, 3, 4, 5], f * 6, size=22))
        c = s.window(
            572,
            6,
            262,
            488,
            f"Tank 1, {run.k // 10} s",
            "wave",
            status="lamp: no water" if out["BrakWody"] else "no lamp",
        )
        b = Box(c.x + 1, c.y + 1, c.w - 2, c.h - 2)
        s.foto(
            b,
            run.picture(
                (2 * b.w, 2 * b.h), f, which=(0,), letter=26, stopped=("NO WATER" if out["BrakWody"] else "", "")
            ),
        )
        frames.append(s.gotowa())
    return frames, [100] * (n - 1) + [1800]


FILMS = {"banner": (banner, 84), "stuck": (stuck, 78), "cycle": (cycle, 80)}


def mp4(frames: list, ms: list[int], path: Path) -> None:
    h, w = frames[0].shape[:2]
    path.parent.mkdir(parents=True, exist_ok=True)
    hold = [frames[-1]] * (ms[-1] // 100 - 1)
    p = subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{w}x{h}",
            "-r",
            "10",
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-crf",
            "17",
            "-preset",
            "medium",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "-map_metadata",
            "-1",
            str(path),
        ],
        stdin=subprocess.PIPE,
    )
    for a in [*frames, *hold]:
        p.stdin.write(a.tobytes())
    p.stdin.close()
    p.wait()


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("names", nargs="*", default=list(FILMS))
    a.add_argument("--mp4", type=Path)
    a.add_argument("--still", type=int, nargs="*", help="only these frames, as PNG in the folder of --mp4")
    a = a.parse_args()
    for name in a.names or FILMS:
        make, quality = FILMS[name]
        frames, ms = make()
        if a.still:
            for k in a.still:
                Image.fromarray(frames[k]).save(a.mp4 / f"{name}_{k}.png")
            continue
        print(name, round(zapisz(frames, ASSETS / f"{name}.webp", ms, quality) / 1e6, 2), "MB")
        if a.mp4:
            mp4(frames, ms, a.mp4 / f"two_tanks_{name}.mp4")
