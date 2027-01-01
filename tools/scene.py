"""Drawing of a running ladder network and of the two tanks, at the full resolution of the windows."""

from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

STYLE = Path(__file__).resolve().parent / "style"
sys.path.insert(0, str(STYLE))

from laddersim.plc import Plc  # noqa: E402

LIVE, FLOW, OFF, INK = (24, 160, 72), (170, 255, 190), (140, 150, 170), (20, 24, 40)
RED, GOLD, NAVY, PAPER = (208, 32, 32), (242, 178, 51), (0, 0, 128), (255, 255, 255)
WATER, DEEP, FOAM, STEEL = (58, 142, 222), (28, 96, 178), (190, 226, 250), (96, 104, 120)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(STYLE / "fonts" / f"LiberationSans-{'Bold' if bold else 'Regular'}.ttf"), size)


def ladder(
    d: ImageDraw.ImageDraw,
    plc: Plc,
    numbers: list[int],
    box: tuple[int, int, int, int],
    phase: float,
    size: int = 21,
    mark: tuple[str, ...] = (),
    marked_text: str = "",
) -> None:
    """Networks inside box (x, y, w, h). Green wires carry current, light dashes show where it flows.

    mark: names of contacts that get a red frame while they conduct.
    """
    nets = [(i, n) for i, n in enumerate(plc.program.networks) if n.number in numbers]
    rows = sum(len(n.lines) for _, n in nets)
    x0, y0, w, h = box
    cw, rh = w / max(len(x) for _, n in nets for x in n.lines), h / rows
    text, small, first = font(size), font(size - 4), 0

    def line(points, live: bool, flows: bool) -> None:
        (ax, ay), (bx, by) = points
        d.line(points, fill=LIVE if live else OFF, width=6 if live else 3)
        if live and flows:
            length = int(abs(bx - ax) + abs(by - ay))
            for k in range(0, length, 2):
                px, py = ax + (bx - ax) * k / max(1, length), ay + (by - ay) * k / max(1, length)
                if (px - py - phase) % 26 < 9:
                    d.rectangle([px - 1, py - 1, px + 1, py + 1], fill=FLOW)

    for i, net in nets:
        live = plc.live[i]

        def at(r: int, c: float, first: int = first) -> tuple[float, float]:
            return x0 + (c + 0.5) * cw, y0 + (first + r + 0.62) * rh

        d.line(
            [(at(0, 0)[0], at(0, 0)[1] - rh * 0.45), (at(0, 0)[0], at(len(net.lines) - 1, 0)[1] + rh * 0.25)],
            fill=LIVE,
            width=7,
        )
        closed = {}
        for e in net.elements:
            value = plc.q.get(e.name, plc.bits.get(e.name, False))
            closed[e.row, e.col] = (
                (not value if e.kind == "NC" else value)
                if e.kind in ("NO", "NC")
                else (plc.q[e.name] if e.kind in ("TON", "TOF", "CTU") else True)
            )
        carries: dict[tuple[int, int], bool] = {}
        for r, row in enumerate(net.lines):
            source = True
            by_col = {e.col: e for e in net.elements if e.row == r}
            c = 1
            while c < len(row):
                if c in by_col:
                    e = by_col[c]
                    source = bool(live.get(e.left)) and closed[r, c]
                    c = e.end
                    continue
                if (r, c) in net.wires:
                    if row[c] == "+":
                        source = bool(live.get(net.wires[r, c]))
                    carries[r, c] = source
                c += 1
        for (r, c), wire in net.wires.items():
            if c == 0 or (c == len(net.lines[r]) - 1 and net.lines[r][c] == "|"):
                continue
            x, y = at(r, c)
            on = bool(live.get(wire))
            if net.lines[r][c] in "-+" and not (net.lines[r][c] == "+" and net.lines[r][c - 1] == " "):
                right = x + cw / 2 if net.lines[r][c + 1 : c + 2] not in ("", " ") else x
                line([(x - cw / 2 if c > 1 else x - cw, y), (right, y)], on, carries.get((r, c), False))
            if net.lines[r][c] in "+|" and (r + 1, c) in net.wires:
                below = any(carries.get((k, c - 1), False) for k in range(r + 1, len(net.lines)))
                feeds_down = net.lines[r + 1][c - 1] == " "
                a, b = at(r + 1, c), (x, y)
                line([b, a] if feeds_down else [a, b], on, below or feeds_down)
        for e in net.elements:
            (xa, y), (xb, _) = at(e.row, e.col), at(e.row, e.end)
            xa, xb, on_left, on_right = xa - cw / 2, xb - cw / 2, bool(live.get(e.left)), bool(live.get(e.right))
            mid, conducts = (xa + xb) / 2, on_left and closed[e.row, e.col]
            if e.kind in ("NO", "NC"):
                g = 10
                line([(xa, y), (mid - g, y)], on_left, on_left)
                line([(mid + g, y), (xb, y)], on_right, conducts)
                if closed[e.row, e.col]:
                    d.rectangle(
                        [mid - g, y - 13, mid + g, y + 13], fill=(150, 235, 170) if conducts else (214, 240, 220)
                    )
                for x in (mid - g, mid + g):
                    d.line([(x, y - 17), (x, y + 17)], fill=LIVE if conducts else INK, width=5)
                if e.kind == "NC":
                    d.line([(mid - g + 1, y + 15), (mid + g - 1, y - 15)], fill=LIVE if conducts else INK, width=4)
                d.text((mid, y - 24), e.name, font=text, fill=INK, anchor="ms")
                if e.name in mark and conducts:
                    half = max(text.getlength(e.name) / 2 + 8, 34)
                    d.rectangle([mid - half, y - 24 - size, mid + half, y + 24], outline=RED, width=5)
                    if marked_text:
                        d.text((mid, y + 27), marked_text, font=font(size, True), fill=RED, anchor="mt")
            elif e.kind in ("COIL", "S", "R"):
                on, g = on_left, 21
                line([(xa, y), (mid - g, y)], on, on)
                line([(mid + g, y), (xb, y)], on, on)
                d.ellipse(
                    [mid - g, y - g, mid + g, y + g],
                    fill=(150, 235, 170) if on else PAPER,
                    outline=LIVE if on else INK,
                    width=5,
                )
                d.rectangle([mid - 7, y - g - 1, mid + 7, y - g + 6], fill=PAPER)
                d.rectangle([mid - 7, y + g - 6, mid + 7, y + g + 1], fill=PAPER)
                if e.kind != "COIL":
                    d.text((mid, y), e.kind, font=font(size, True), fill=INK, anchor="mm")
                d.text((mid, y - g - 7), e.name, font=font(size, True), fill=INK, anchor="ms")
            else:
                top, bottom = y - rh * 0.40, y + rh * 0.26
                line([(xa, y), (xa + 8, y)], on_left, on_left)
                line([(xb - 8, y), (xb, y)], on_right, conducts)
                d.rectangle(
                    [xa + 8, top, xb - 8, bottom], fill=(246, 246, 238), outline=LIVE if on_left else INK, width=4
                )
                part = plc.elapsed[e.name] / e.preset
                d.rectangle(
                    [xa + 16, bottom - 15, xa + 16 + (xb - xa - 32) * part, bottom - 7], fill=RED if part >= 1 else GOLD
                )
                d.rectangle([xa + 16, bottom - 15, xb - 16, bottom - 7], outline=STEEL, width=2)
                d.text((xa + 16, top + 10), e.kind, font=font(size - 2, True), fill=NAVY, anchor="lt")
                d.text(
                    (xb - 16, top + 11),
                    f"{plc.elapsed[e.name] / 1000:.0f} / {e.preset // 1000} s",
                    font=small,
                    fill=INK,
                    anchor="rt",
                )
        first += len(net.lines)


def _pump(d: ImageDraw.ImageDraw, x: float, y: float, r: float, on: bool, angle: float) -> None:
    d.ellipse([x - r, y - r, x + r, y + r], fill=(150, 235, 170) if on else (226, 226, 226), outline=INK, width=4)
    pts = [
        (x + (r - 7) * math.cos(angle + k * 2 * math.pi / 3), y + (r - 7) * math.sin(angle + k * 2 * math.pi / 3))
        for k in range(3)
    ]
    d.polygon(pts, fill=LIVE if on else STEEL)


def tanks(
    area: tuple[int, int],
    level,
    pumps,
    said: dict[str, bool],
    truth: dict[str, bool],
    spilling,
    frame: int,
    stopped: tuple[str, str] = ("", ""),
    which: tuple[int, ...] = (0, 1),
    source: bool = True,
    letter: int = 21,
) -> Image.Image:
    """The process. A sensor is a lamp at the side of the tank: gold says yes, white says no, a red cross: it lies."""
    w, h = area
    im = Image.new("RGB", area, (236, 241, 246))
    d = ImageDraw.Draw(im)
    ground, top, cell = h - 26, int(h * 0.27), w / len(which)
    d.rectangle([0, ground, w, h], fill=(176, 182, 190))
    text, bold = font(letter), font(letter, True)
    pipe = 26
    d.line([(0, pipe), (w, pipe)], fill=STEEL, width=16)
    d.line([(0, pipe), (w, pipe)], fill=WATER if source else (206, 210, 216), width=8)
    for slot, i in enumerate(which):
        left = cell * slot + cell * 0.07
        right = cell * (slot + 1) - text.getlength("Polowa2") - 46
        deep = ground - 10 - top
        surface = ground - 10 - deep * level[i] / 100
        inlet = left + (right - left) * 0.5
        d.line([(inlet, pipe), (inlet, top - 16)], fill=STEEL, width=16)
        d.rectangle([left, top, right, ground - 6], fill=(250, 252, 254))
        if pumps[i] and source:
            for k in range(-2, 3):
                d.line(
                    [(inlet + k * 3, top - 18), (inlet + k * 3, surface)],
                    fill=WATER if (k + frame) % 2 else FOAM,
                    width=3,
                )
        if level[i] > 0.3:
            wave = 3.5 if pumps[i] else 1.2
            shape = [(x, surface + wave * math.sin(x / 13 + frame * 0.9)) for x in range(int(left), int(right) + 1, 3)]
            d.polygon([*shape, (right, ground - 8), (left, ground - 8)], fill=WATER)
            d.line(shape, fill=FOAM, width=4)
            for k in range(3):
                bx = left + 14 + (k * 37 + i * 19) % max(1, right - left - 28)
                by = ground - 52 - (frame * 7 + k * 61) % max(20, ground - 66 - surface)
                if pumps[i] and by > surface + 10:
                    d.ellipse([bx, by, bx + 7, by + 7], outline=FOAM, width=2)
        d.line([(left, top), (left, ground - 6), (right, ground - 6), (right, top)], fill=INK, width=7)
        if spilling[i]:
            for x, sign in ((left, -1), (right, 1)):
                for k in range(3):
                    off = sign * (7 + 4 * k)
                    d.line(
                        [(x, top - 3), (x + off, top + 5), (x + off, ground)],
                        fill=(WATER, FOAM, DEEP)[(k + frame) % 3],
                        width=5,
                    )
            grow = min(1.0, spilling[i] / 14)
            d.ellipse(
                [left - 20 - cell * 0.1 * grow, ground - 1, right + 20 + cell * 0.22 * grow, ground + 19], fill=WATER
            )
        _pump(d, inlet, (pipe + top) / 2 + 2, 21, pumps[i], frame * 0.7 if pumps[i] else -math.pi / 2)
        d.text((inlet - 30, (pipe + top) / 2 + 2), f"P{i + 1}", font=bold, fill=INK, anchor="rm")
        for name, mark in ((f"Pelny{i + 1}", 80), (f"Polowa{i + 1}", 50)):
            y = ground - 10 - deep * mark / 100
            d.line([(left, y), (left + 14, y)], fill=INK, width=3)
            d.line([(right - 14, y), (right + 16, y)], fill=INK, width=3)
            lies = said[name] != truth[name]
            d.ellipse(
                [right + 15, y - 11, right + 37, y + 11],
                fill=GOLD if said[name] else PAPER,
                outline=RED if lies else INK,
                width=4,
            )
            if lies:
                for s in (-1, 1):
                    d.line([(right + 14, y - 12 * s), (right + 38, y + 12 * s)], fill=RED, width=5)
            d.text((right + 42, y), name, font=text, fill=RED if lies else INK, anchor="lm")
        note = "OVERFLOW" if spilling[i] else stopped[i]
        middle = (left + right) / 2
        d.text((middle, ground - 14), f"{level[i]:.0f} %", font=bold, fill=PAPER if level[i] > 14 else INK, anchor="mb")
        if note:
            size = letter
            while font(size, True).getlength(note) > right - left - 24:
                size -= 1
            label = font(size, True)
            half = label.getlength(note) / 2 + 8
            y = top + 40
            d.rectangle(
                [middle - half, y - 17, middle + half, y + 17], fill=RED if spilling[i] else GOLD, outline=INK, width=3
            )
            d.text((middle, y), note, font=label, fill=PAPER if spilling[i] else INK, anchor="mm")
    return im
