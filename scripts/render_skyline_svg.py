#!/usr/bin/env python3
"""
Render data/contributions.json as a contribution calendar that morphs from the
flat GitHub grid into a 3D skyline and back, on a loop.

Look inspired by the "contribution-skyline" React component by kedhareswer
(https://21st.dev/@kedhareswer/components/contribution-skyline). READMEs can't
run React, so this is an independent SVG version animated with SMIL.

Writes skyline.svg (animated) and skyline-static.svg (the 3D view, standing
still, served to people who prefer reduced motion).

    python scripts/render_skyline_svg.py [data.json] [output_dir]
"""
import datetime
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "data", "contributions.json")
OUT_DIR = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..")

BG, BG2 = "#0d1117", "#111722"
FRAME, MUTED, INK, GREEN = "#30363d", "#7d8590", "#e6edf3", "#39d353"
LEVELS = ["#1c232d", "#0e6b35", "#1a8f42", "#2bb04a", "#39d353"]

W, H = 860, 470
PAD = 24
TITLEBAR_H = 30
CELL, TILE = 15, 0.82          # grid pitch in px, tile size as a share of it
MAX_H = 95                     # px height of the busiest day; others are linear
YAW, PITCH = math.radians(28), math.radians(36)

# loop timeline (seconds)
LOOP = 18.0
TILT = (1.5, 3.0)              # flat grid tips over into the 3D view
GROW, GROW_SWEEP = 0.9, 1.6    # each tower's rise, and the left-to-right delay
SINK = (15.0, 16.0)            # towers drop
UNTILT = (16.2, 17.5)          # back to the flat grid
EASE = ".4 0 .2 1"


def short(d_str):
    d = datetime.date.fromisoformat(d_str)
    return f"{d.strftime('%b')} {d.day}"


def span(s):
    return f"{short(s['start'])} – {short(s['end'])}" if s.get("length") else "—"


def shade(color, k):
    return "#" + "".join(f"{int(int(color[i:i+2], 16) * k):02x}" for i in (1, 3, 5))


def pts(points):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in points)


def render(data, animated):
    days = data["days"]
    first = datetime.date.fromisoformat(days[0]["date"])
    lead = (first.weekday() + 1) % 7                       # weeks start on Sunday
    cells = []
    for d in days:
        date = datetime.date.fromisoformat(d["date"])
        n = (date - first).days + lead
        cells.append((n // 7, n % 7, date, d))
    weeks = cells[-1][0] + 1
    peak = max(d["count"] for d in days) or 1

    flat_x = (W - weeks * CELL) / 2
    flat_y = TITLEBAR_H + (H - TITLEBAR_H - 7 * CELL) / 2
    iso_w = (weeks * math.cos(YAW) + 7 * math.sin(YAW)) * CELL
    iso_h = (weeks * math.sin(YAW) + 7 * math.cos(YAW)) * math.sin(PITCH) * CELL
    iso_x = (W - iso_w) / 2 + 7 * math.sin(YAW) * CELL
    iso_y = TITLEBAR_H + (H - TITLEBAR_H - iso_h) / 2 + 8

    def flat(w, d):
        return flat_x + w * CELL, flat_y + d * CELL

    def iso(w, d, z=0.0):
        return (iso_x + (w * math.cos(YAW) - d * math.sin(YAW)) * CELL,
                iso_y + (w * math.sin(YAW) + d * math.cos(YAW)) * math.sin(PITCH) * CELL - z)

    def animate(attr, stops):
        """stops: [(seconds, value), ...] covering 0..LOOP."""
        if not animated:
            return ""
        return (f'<animate attributeName="{attr}" dur="{LOOP:g}s" repeatCount="indefinite" calcMode="spline" '
                f'keyTimes="{";".join(f"{t / LOOP:.4g}" for t, _ in stops)}" '
                f'keySplines="{";".join([EASE] * (len(stops) - 1))}" '
                f'values="{";".join(v for _, v in stops)}"/>')

    def tilt(attr, a, b):
        return animate(attr, [(0, a), (TILT[0], a), (TILT[1], b), (UNTILT[0], b), (UNTILT[1], a), (LOOP, a)])

    total, best = data["total_contributions"], data["best_day"]
    p = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        'font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">',
        f'<title>{total:,} contributions in the last year</title>',
        f'<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BG2}"/>'
        f'<stop offset="1" stop-color="{BG}"/></linearGradient></defs>',
        f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="12" fill="url(#bg)" stroke="{FRAME}"/>',
        f'<line x1="0" y1="{TITLEBAR_H}" x2="{W}" y2="{TITLEBAR_H}" stroke="{FRAME}"/>',
    ]
    for i, dot in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        p.append(f'<circle cx="{20 + i*16}" cy="{TITLEBAR_H/2}" r="5" fill="{dot}"/>')
    p.append(f'<text x="{W/2}" y="{TITLEBAR_H/2 + 4}" fill="{MUTED}" font-size="12" text-anchor="middle">'
             f'{data["username"].lower()}@github: ~$ ./skyline.sh</text>')

    # ---- month labels, travelling along the front edge of the grid -----------
    labels = []
    for w, dow, date, _ in cells:
        if (not labels or date.month != labels[-1][1].month):
            labels.append((w, date))
    for i, (w, date) in enumerate(labels):
        if i + 1 < len(labels) and labels[i + 1][0] - w < 3:
            continue                                       # partial month, no room
        if weeks - w < 2:
            continue
        (fx, fy), (ix, iy) = flat(w, 8.1), iso(w, 8.1)
        p.append(f'<text x="{ix:.1f}" y="{iy:.1f}" fill="{MUTED}" font-size="11">{date.strftime("%b")}'
                 f'{tilt("x", f"{fx:.1f}", f"{ix:.1f}")}{tilt("y", f"{fy:.1f}", f"{iy:.1f}")}</text>')

    # ---- days, painted back to front -----------------------------------------
    cells.sort(key=lambda c: c[0] * math.sin(YAW) + c[1] * math.cos(YAW))
    for w, dow, _, d in cells:
        z = MAX_H * d["count"] / peak
        color = LEVELS[min(d["level"], 4)]
        a, b = w + TILE, dow + TILE
        corners = [(w, dow), (a, dow), (a, b), (w, b)]
        f = [flat(*c) for c in corners]
        base = [iso(*c) for c in corners]
        if not z:
            p.append(f'<polygon points="{pts(base)}" fill="{color}">{tilt("points", pts(f), pts(base))}</polygon>')
            continue
        top = [iso(*c, z) for c in corners]
        rise = TILT[1] + GROW_SWEEP * w / weeks
        # (flat shape, tilted but not risen, risen, fill); the walls start collapsed on their base edge
        faces = [
            ([f[3], f[2], f[2], f[3]], [base[3], base[2], base[2], base[3]], [top[3], top[2], base[2], base[3]], 0.72),
            ([f[1], f[2], f[2], f[1]], [base[1], base[2], base[2], base[1]], [top[1], top[2], base[2], base[1]], 0.5),
            (f, base, top, 1),
        ]
        for s0, s1, s2, k in faces:
            s0, s1, s2 = pts(s0), pts(s1), pts(s2)
            anim = animate("points", [(0, s0), (TILT[0], s0), (TILT[1], s1), (rise + 0.01, s1), (rise + GROW, s2),
                                      (SINK[0], s2), (SINK[1], s1), (UNTILT[0], s1), (UNTILT[1], s0), (LOOP, s0)])
            p.append(f'<polygon points="{s2}" fill="{shade(color, k)}">{anim}</polygon>')

    # ---- stats in the two corners the skyline leaves empty -------------------
    def stat(x, y, label, value, unit, caption):
        p.append(f'<text x="{x}" y="{y}" fill="{MUTED}" font-size="12">{label}</text>'
                 f'<text x="{x}" y="{y+29}" fill="{GREEN}" font-size="28" font-weight="700">{value:,}'
                 f'<tspan dx="7" fill="{INK}" font-size="12" font-weight="400">{unit}</tspan></text>'
                 f'<text x="{x}" y="{y+48}" fill="{MUTED}" font-size="12">{caption}</text>')

    cur, lng, rng = data["current_streak"], data["longest_streak"], data["range"]
    stat(W - 350, TITLEBAR_H + 32, "1 year total", total, "contributions",
         f"{short(rng['start'])} {rng['start'][:4]} – now")
    stat(W - 170, TITLEBAR_H + 32, "Busiest day", best["count"], "contributions",
         short(best["date"]) if best["count"] else "—")
    stat(PAD, H - 72, "Longest streak", lng["length"], "days", span(lng))
    stat(PAD + 180, H - 72, "Current streak", cur["length"], "days", span(cur))

    lx, ly = W - PAD - 150, H - 34
    p.append(f'<text x="{lx}" y="{ly+10}" fill="{MUTED}" font-size="12">Less</text>')
    for i, c in enumerate(LEVELS):
        p.append(f'<rect x="{lx + 36 + i*16}" y="{ly}" width="12" height="12" rx="2" fill="{c}"/>')
    p.append(f'<text x="{lx + 121}" y="{ly+10}" fill="{MUTED}" font-size="12">More</text></svg>')
    return "".join(p)


if __name__ == "__main__":
    with open(SRC, "r", encoding="utf-8") as fh:
        contributions = json.load(fh)
    for name, animated in (("skyline.svg", True), ("skyline-static.svg", False)):
        svg = render(contributions, animated)
        with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(svg)
        print(f"wrote {name}: {W} x {H}, {len(svg) // 1024} KB")
