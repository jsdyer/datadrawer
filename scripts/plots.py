"""Small, self-contained illustrations. The returned coordinates drive accessible inspection."""

import math
from html import escape

# Background, lettering, main series, second series. Use dashes as well as colour.
INK = {
    "night": ("#192745", "#f9f5e9", "#ffbf57", "#8fe4ee"),
    "lagoon": ("#083d47", "#ebfcfa", "#7cf3cf", "#ffc578"),
    "maple": ("#fff0da", "#612f1b", "#bc4724", "#146884"),
    "paper": ("#fff8e9", "#293847", "#146fa1", "#b5452e"),
    "meadow": ("#203e38", "#fffbee", "#d1ef75", "#ffb676"),
    "ice": ("#dff2fa", "#13374d", "#096b9f", "#b34628"),
    "orchid": ("#382454", "#fff3fb", "#f0a5ee", "#8de7d4"),
    "mint": ("#e1f4e7", "#163a38", "#007368", "#b74522"),
}
W, H = 540, 260


def blend(a, b, p):
    return "#" + "".join(
        f"{round(int(a[i:i+2],16)*(1-p)+int(b[i:i+2],16)*p):02x}" for i in (1, 3, 5)
    )


def short(v):
    if abs(v) < 1e-12:
        return "0"
    for scale, suffix in [(1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "k")]:
        if abs(v) >= scale:
            return f"{v/scale:.4g}" + suffix
    return f"{v:.5g}"


def ticks(low, high):
    target = (high - low) / 3
    power = 10 ** math.floor(math.log10(target))
    step = next(
        n * power for n in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10) if n * power >= target
    )
    return [i * step for i in range(math.floor(low / step), math.ceil(high / step) + 1)]


def draw(style, palette, points, clock, breaks, labels, slug, legend, *, whole=False, share=False):
    bg, fg, a, b = INK[palette]
    bits = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="system-ui,sans-serif" font-size="17" fill="{fg}"><rect width="100%" height="100%" fill="{bg}"/>'
    ]
    add = bits.append

    def text(x, y, s, anchor="middle", size=17, *, fit=None):
        limit = f' textLength="{fit}" lengthAdjust="spacingAndGlyphs"' if fit else ""
        add(
            f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anchor}" font-size="{size}"{limit}>{escape(str(s))}</text>'
        )

    def rect(x, y, w, h, c):
        add(
            f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" fill="{c}"/>'
        )

    def dot(x, y, c, r=4):
        add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{c}"/>')

    def key(x, y, c, s):
        rect(x, y - 14, 16, 16, c)
        text(x + 24, y, s, "start")

    dates = [p[0] for p in points]
    ys = [v for p in points for v in p[1:] if v is not None]
    lo, hi = min(ys), max(ys)
    pos = []

    def ends(left, right):
        text(left, 244, labels[0], "start")
        text(right, 244, labels[-1], "end")

    if style in ("calendar", "tiles"):
        sam = slug == "groundhog"
        first = int(dates[0][:4])
        last = int(dates[-1][:4])
        month = style == "calendar"
        cols = 12 if month else 5 if sam else 25
        rows = last - first + 1 if month else math.ceil((last - first + 1) / cols)
        dx = (460 if not sam else 300) / cols
        left = 72 if not sam else 148
        dy = 184 / rows
        if month:
            for i, m in enumerate("JFMAMJJASOND"):
                text(left + (i + 0.5) * dx, 22, m)
        else:
            text(left, 21, f"{cols} years per row   →", "start")
        for i in range(rows):
            if i % max(1, math.ceil(19 / dy)) == 0:
                text(
                    left - 10,
                    31 + dy * (i + 0.5) + 5,
                    first + i * (1 if month else cols),
                    "end",
                    16,
                )
        for t, v in points:
            year = int(t[:4]) - first
            row, col = (year, int(t[5:7]) - 1) if month else divmod(year, cols)
            x, y = left + col * dx, 31 + row * dy
            c = (
                (a if v else b)
                if sam
                else blend(bg, a, 0.16 + 0.84 * (v - lo) / (hi - lo))
            )
            rect(x + 1, y + 0.6, dx - 2, max(0.5, dy - 1.2), c)
            if sam:
                add(
                    f'<text x="{x+dx/2}" y="{y+dy/2+6}" text-anchor="middle" fill="{bg}">{"●" if v else "○"}</text>'
                )
            pos.append([round(x + dx / 2, 2), round(y + dy / 2, 2)])
        if sam:
            key(90, 246, a, "●  Shadow")
            key(289, 246, b, "○  No shadow")
        else:
            for i in range(60):
                rect(177 + 3 * i, 230, 3.1, 15, blend(bg, a, 0.16 + 0.84 * i / 59))
            text(162, 244, short(lo), "end")
            text(372, 244, short(hi), "start")
    elif style == "stripes":
        left = 18
        right = 522
        first, last = int(dates[0][:4]), int(dates[-1][:4])
        dx = (right - left) / (last - first + 1)
        for t, v in points:
            x = left + (int(t[:4]) - first) * dx
            rect(
                x,
                43,
                dx + 0.1,
                172,
                blend(
                    "#f2ece1",
                    "#084a94" if v < 0 else "#ad1f27",
                    min(1, abs(v) / max(abs(lo), hi)),
                ),
            )
            pos.append([round(x + dx / 2, 2), 130])
        key(21, 27, "#326eae", f"Cooler ({lo:+g}° min)")
        key(304, 27, "#c33f39", f"Warmer ({hi:+g}° max)")
        ends(left, right)
    else:
        bars = style in ("bars", "balance", "dots", "lollipops")
        if bars:
            lo = min(0, lo)
            hi = max(0, hi)
        scale = ticks(lo, hi)
        if style == "log":
            if lo <= 0:
                raise ValueError("A logarithmic chart needs positive values")
            low, high = math.floor(math.log10(lo)), math.ceil(math.log10(hi))
            stride = max(1, math.ceil((high - low) / 5))
            scale = [10**n for n in range(low, high + stride, stride)]
        elif whole:
            step = max(1, math.ceil((hi - lo) / 4))
            scale = list(
                range(
                    math.floor(lo / step) * step, math.ceil(hi / step) * step + 1, step
                )
            )
        if slug == "ice" or (share and scale[-1] > 100):
            scale = [0, 25, 50, 75, 100]
        if len({short(y) for y in scale}) != len(scale):
            scale = [lo, hi]
        axis = [short(y) for y in scale]
        if len(set(axis)) != len(axis):
            axis = [f"{y:g}" for y in scale]
        left = max(50, max(map(len, axis)) * 10 + 22)
        right = 516
        top = 49 if legend else 20
        bottom = 211
        y = lambda v: bottom - (v - scale[0]) / (scale[-1] - scale[0]) * (bottom - top)
        if style == "log":
            y = lambda v: bottom - math.log(v / scale[0]) / math.log(scale[-1] / scale[0]) * (bottom - top)
        for val, s in zip(scale, axis):
            rect(
                left,
                y(val),
                right - left,
                1.6 if val == 0 else 1,
                blend(bg, fg, 0.62 if val == 0 else 0.23),
            )
            text(left - 10, y(val) + 6, s, "end")
        span = clock[-1] - clock[0]
        width = (
            min(
                48,
                (right - left)
                * min(z - x for x, z in zip(clock, clock[1:]))
                / span
                * 0.78,
            )
            if bars
            else 0
        )
        xs = [
            left + width / 2 + (right - left - width) * (t - clock[0]) / span
            for t in clock
        ]
        if legend:
            # Keep full names in the 49-unit header. Allow for wider capitals
            # and use two baselines if either name could run into its neighbour.
            def budget(name, size=17):
                return sum(size if c.isupper() or c in "mw" else size - 6 for c in name)

            stacked = left + 36 + budget(legend[0]) > 278 or 329 + budget(legend[1]) > W - 12
            for i, name in enumerate(legend):
                x = left if stacked or i == 0 else 290
                baseline = (18, 41)[i] if stacked else 27
                if i == 0:
                    rect(x, baseline - 8, 28, 4, a)
                else:
                    for j in (0, 12, 24):
                        rect(x + j, baseline - 8, 7, 4, b)
                start = x + (39 if stacked or i else 36)
                space = W - 12 - start
                size = 16 if stacked else 17
                fit = space if budget(name, size) > space else None
                text(start, baseline, name, "start", size, fit=fit)
        for col, c in enumerate((a, b)[: len(points[0]) - 1], 1):
            run = []

            def finish():
                if len(run) == 1:
                    dot(*run[0], c)
                if len(run) > 1:
                    path = "M" + " L".join(f"{x:.2f},{yy:.2f}" for x, yy in run)
                    if not legend:
                        add(
                            f'<path d="{path} V{bottom} H{run[0][0]:.2f} Z" fill="{c}" opacity=".14"/>'
                        )
                    dash = ' stroke-dasharray="8 5"' if col == 2 else ""
                    add(
                        f'<path d="{path}" stroke="{c}" fill="none" stroke-width="{2.4 if len(points)>140 else 3.4}" stroke-linejoin="round"{dash}/>'
                    )
                    if len(points) <= 18:
                        for pt in run:
                            dot(*pt, c)
                run.clear()

            for i, (x, p) in enumerate(zip(xs, points)):
                v = p[col]
                if i in breaks or v is None:
                    finish()
                if v is None:
                    continue
                if bars:
                    colour = b if v < 0 else c
                    if style == "lollipops":
                        rect(x-1.4, min(y(v), y(0)), 2.8, abs(y(v)-y(0)), colour)
                        dot(x, y(v), colour, min(7, width/2))
                        continue
                    if v:
                        rect(
                            x - (1 if style == "dots" else max(0.6, width) / 2),
                            min(y(v), y(0)),
                            2 if style == "dots" else max(0.6, width),
                            abs(y(v) - y(0)),
                            colour,
                        )
                    if style == "dots" or not v:
                        dot(x, y(v), colour, 5 if style == "dots" else 1.6)
                else:
                    run.append((x, y(v)))
            finish()
        pos = [
            [round(x, 2), round(y(next(v for v in p[1:] if v is not None)), 2)]
            for x, p in zip(xs, points)
        ]
        ends(left, right)
        mid = min(range(len(xs)), key=lambda i: abs(xs[i] - (left + right) / 2))
        if (
            len(labels[0]) + len(labels[-1]) < 24
            and abs(xs[mid] - (left + right) / 2) < 57
        ):
            text(xs[mid], 244, labels[mid])
    return "".join(bits) + "</svg>", pos
