"""Minimal SVG writer for make_images.py (standard library only)."""
from html import escape
from pathlib import Path

FONT = "Segoe UI, Arial, Helvetica, sans-serif"

# Wire colours used in every wiring image and in the README tables.
WIRE = {
    "5V": "#d32f2f", "3V3": "#f57c00", "GND": "#212121", "ECG": "#c9a100", "LO": "#8d8d8d",
    "SDA": "#1e66d0", "SCL": "#2e9d3a", "TX": "#8e24aa", "RX": "#795548", "JOY": "#00897b",
    "BTN": "#ec407a", "SW": "#4fc3f7", "GREEN": "#43a047", "RED": "#b71c1c", "BUZ": "#5e35b1",
    "BAT": "#d32f2f",
}


def _fmt(v):
    return f"{v:.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


class Svg:
    def __init__(self, width, height, background="#ffffff"):
        self.width, self.height = width, height
        self.defs, self.parts = [], []
        if background:
            self.rect(0, 0, width, height, fill=background)

    # ---- primitives
    def raw(self, s):
        self.parts.append(s)

    def _el(self, tag, attrs, body=None):
        a = " ".join(f'{k.rstrip("_").replace("_", "-")}="{_fmt(v)}"' for k, v in attrs.items() if v is not None)
        self.parts.append(f"<{tag} {a}/>" if body is None else f"<{tag} {a}>{body}</{tag}>")

    def rect(self, x, y, w, h, fill="none", stroke=None, sw=1.0, rx=0, **kw):
        self._el("rect", dict(x=x, y=y, width=w, height=h, rx=rx or None, fill=fill, stroke=stroke,
                              stroke_width=sw if stroke else None, **kw))

    def circle(self, cx, cy, r, fill="none", stroke=None, sw=1.0, **kw):
        self._el("circle", dict(cx=cx, cy=cy, r=r, fill=fill, stroke=stroke, stroke_width=sw if stroke else None, **kw))

    def ellipse(self, cx, cy, rx, ry, fill="none", stroke=None, sw=1.0, **kw):
        self._el("ellipse", dict(cx=cx, cy=cy, rx=rx, ry=ry, fill=fill, stroke=stroke,
                                 stroke_width=sw if stroke else None, **kw))

    def line(self, x1, y1, x2, y2, stroke="#000", sw=1.0, dash=None, cap="round", **kw):
        self._el("line", dict(x1=x1, y1=y1, x2=x2, y2=y2, stroke=stroke, stroke_width=sw,
                              stroke_dasharray=dash, stroke_linecap=cap, **kw))

    def polyline(self, pts, stroke="#000", sw=1.0, fill="none", dash=None, **kw):
        p = " ".join(f"{_fmt(float(x))},{_fmt(float(y))}" for x, y in pts)
        self._el("polyline", dict(points=p, fill=fill, stroke=stroke, stroke_width=sw, stroke_dasharray=dash,
                                  stroke_linejoin="round", stroke_linecap="round", **kw))

    def polygon(self, pts, fill="none", stroke=None, sw=1.0, **kw):
        p = " ".join(f"{_fmt(float(x))},{_fmt(float(y))}" for x, y in pts)
        self._el("polygon", dict(points=p, fill=fill, stroke=stroke, stroke_width=sw if stroke else None,
                                 stroke_linejoin="round", **kw))

    def path(self, d, fill="none", stroke=None, sw=1.0, **kw):
        self._el("path", dict(d=d, fill=fill, stroke=stroke, stroke_width=sw if stroke else None,
                              stroke_linejoin="round", stroke_linecap="round", **kw))

    def text(self, x, y, s, size=12, fill="#222", anchor="start", weight="normal", rotate=None,
             valign="central", italic=False, family=FONT):
        transform = f"rotate({_fmt(float(rotate))} {_fmt(float(x))} {_fmt(float(y))})" if rotate else None
        self._el("text", dict(x=x, y=y, font_family=family, font_size=size, fill=fill, text_anchor=anchor,
                              font_weight=weight, font_style="italic" if italic else None,
                              dominant_baseline=valign, transform=transform), escape(str(s)))

    def lines(self, x, y, rows, size=12, gap=1.35, **kw):
        for i, row in enumerate(rows):
            self.text(x, y + i * size * gap, row, size=size, **kw)

    # ---- composite helpers
    def title(self, text, subtitle=None):
        self.text(20, 26, text, size=20, weight="600", fill="#1a1a1a")
        if subtitle:
            self.text(20, 50, subtitle, size=13, fill="#555")

    def wire(self, pts, color, sw=3.2, dots=True, dash=None, radius=10):
        """A jumper wire through the given points, with rounded corners and a white halo
        underneath so that crossings stay readable."""
        d = self._rounded(pts, radius)
        self.path(d, stroke="#ffffff", sw=sw + 3)
        self.path(d, stroke=color, sw=sw, stroke_dasharray=dash)
        if dots:
            for x, y in (pts[0], pts[-1]):
                self.circle(x, y, sw * 0.95, fill=color, stroke="#ffffff", sw=1)

    @staticmethod
    def _rounded(pts, r):
        import math
        out = [f"M {_fmt(float(pts[0][0]))} {_fmt(float(pts[0][1]))}"]
        for i in range(1, len(pts) - 1):
            (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
            d1, d2 = math.hypot(x1 - x0, y1 - y0), math.hypot(x2 - x1, y2 - y1)
            rr = min(r, d1 / 2, d2 / 2)
            if rr <= 0:
                out.append(f"L {_fmt(float(x1))} {_fmt(float(y1))}")
                continue
            ax, ay = x1 - (x1 - x0) / d1 * rr, y1 - (y1 - y0) / d1 * rr
            bx, by = x1 + (x2 - x1) / d2 * rr, y1 + (y2 - y1) / d2 * rr
            out.append(f"L {_fmt(float(ax))} {_fmt(float(ay))} Q {_fmt(float(x1))} {_fmt(float(y1))} "
                       f"{_fmt(float(bx))} {_fmt(float(by))}")
        out.append(f"L {_fmt(float(pts[-1][0]))} {_fmt(float(pts[-1][1]))}")
        return " ".join(out)

    def tag(self, x, y, text, color="#333", size=11, anchor="start", bg="#ffffff"):
        """Text with a white box behind it, for labels that sit on top of wires."""
        w = len(str(text)) * size * 0.58 + 8
        x0 = {"start": x - 4, "middle": x - w / 2, "end": x - w + 4}[anchor]
        self.rect(x0, y - size * 0.75, w, size * 1.5, fill=bg, stroke=color, sw=0.8, rx=3)
        self.text(x, y, text, size=size, fill=color, anchor=anchor, weight="600")

    def legend(self, x, y, items, size=12, title="Wire colours"):
        self.text(x, y, title, size=size, weight="600")
        for i, (color, label) in enumerate(items):
            yy = y + 20 + i * (size + 8)
            self.line(x, yy, x + 26, yy, stroke=color, sw=4)
            self.text(x + 34, yy, label, size=size, fill="#333")

    def jumper(self, p1, p2, color, d1=(0, -1), d2=(0, 1), bend=70, sw=3.2):
        """Curved jumper wire from p1 to p2. d1/d2: direction the wire leaves each pin.
        bend: one number, or (bend at p1, bend at p2)."""
        (x1, y1), (x2, y2) = p1, p2
        b1, b2 = bend if isinstance(bend, (tuple, list)) else (bend, bend)
        c1 = (x1 + d1[0] * b1, y1 + d1[1] * b1)
        c2 = (x2 + d2[0] * b2, y2 + d2[1] * b2)
        d = (f"M {_fmt(float(x1))} {_fmt(float(y1))} C {_fmt(float(c1[0]))} {_fmt(float(c1[1]))}, "
             f"{_fmt(float(c2[0]))} {_fmt(float(c2[1]))}, {_fmt(float(x2))} {_fmt(float(y2))}")
        self.path(d, stroke="#ffffff", sw=sw + 3)
        self.path(d, stroke=color, sw=sw)
        for x, y in (p1, p2):
            self.circle(x, y, sw * 0.95, fill=color, stroke="#ffffff", sw=1)

    def arrow(self, x1, y1, x2, y2, color="#333", sw=2.0, head=9, dash=None, both=False):
        import math
        self.line(x1, y1, x2, y2, stroke=color, sw=sw, dash=dash)
        for (ax, ay, bx, by) in ([(x1, y1, x2, y2)] + ([(x2, y2, x1, y1)] if both else [])):
            a = math.atan2(by - ay, bx - ax)
            p1 = (bx - head * math.cos(a - 0.4), by - head * math.sin(a - 0.4))
            p2 = (bx - head * math.cos(a + 0.4), by - head * math.sin(a + 0.4))
            self.polygon([(bx, by), p1, p2], fill=color)

    def box(self, x, y, w, h, title, rows=(), fill="#f5f7fa", stroke="#8a96a3", title_fill="#1a1a1a",
            size=12, rx=8, title_size=None):
        self.rect(x, y, w, h, fill=fill, stroke=stroke, sw=1.4, rx=rx)
        ts = title_size or size + 2
        self.text(x + w / 2, y + 16, title, size=ts, anchor="middle", weight="700", fill=title_fill)
        for i, row in enumerate(rows):
            self.text(x + w / 2, y + 16 + ts * 0.9 + (i + 0.6) * size * 1.35, row, size=size,
                      anchor="middle", fill="#333")

    def flag(self, x, y, text, color, side="right", size=11):
        """Net label: a small tag attached to (x, y) on the given side."""
        w = len(text) * size * 0.62 + 12
        h = size + 8
        if side == "right":
            self.polygon([(x, y), (x + 7, y - h / 2), (x + 7 + w, y - h / 2), (x + 7 + w, y + h / 2), (x + 7, y + h / 2)],
                         fill="#ffffff", stroke=color, sw=1.6)
            self.text(x + 7 + w / 2, y, text, size=size, fill=color, anchor="middle", weight="700")
        elif side == "left":
            self.polygon([(x, y), (x - 7, y - h / 2), (x - 7 - w, y - h / 2), (x - 7 - w, y + h / 2), (x - 7, y + h / 2)],
                         fill="#ffffff", stroke=color, sw=1.6)
            self.text(x - 7 - w / 2, y, text, size=size, fill=color, anchor="middle", weight="700")
        elif side == "up":
            self.polygon([(x, y), (x - w / 2, y - 7), (x - w / 2, y - 7 - h), (x + w / 2, y - 7 - h), (x + w / 2, y - 7)],
                         fill="#ffffff", stroke=color, sw=1.6)
            self.text(x, y - 7 - h / 2, text, size=size, fill=color, anchor="middle", weight="700")
        else:  # down
            self.polygon([(x, y), (x - w / 2, y + 7), (x - w / 2, y + 7 + h), (x + w / 2, y + 7 + h), (x + w / 2, y + 7)],
                         fill="#ffffff", stroke=color, sw=1.6)
            self.text(x, y + 7 + h / 2, text, size=size, fill=color, anchor="middle", weight="700")

    def table(self, x, y, rows, widths, size=12, header=True, row_h=None, colors=None):
        """Simple table; rows is a list of tuples of strings. colors: optional list of row text colours."""
        rh = row_h or size * 1.9
        total = sum(widths)
        for i, row in enumerate(rows):
            yy = y + i * rh
            fill = "#e8eef5" if header and i == 0 else ("#ffffff" if i % 2 else "#f7f9fb")
            self.rect(x, yy, total, rh, fill=fill, stroke="#c9d2dc", sw=0.8)
            cx = x
            for j, (cell, w) in enumerate(zip(row, widths)):
                color = colors[i] if colors and colors[i] and j == 0 else "#222"
                self.text(cx + 8, yy + rh / 2, cell, size=size, fill=color,
                          weight="700" if (header and i == 0) else "normal")
                cx += w

    def note(self, x, y, rows, size=12, width=None, fill="#fff8e1", stroke="#f0c36d"):
        h = len(rows) * size * 1.4 + 12
        w = width or max(len(r) for r in rows) * size * 0.56 + 20
        self.rect(x, y, w, h, fill=fill, stroke=stroke, rx=6)
        self.lines(x + 10, y + 6 + size * 0.75, rows, size=size, gap=1.4, fill="#4a3b00")

    def save(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        defs = f"<defs>{''.join(self.defs)}</defs>" if self.defs else ""
        body = "\n".join(self.parts)
        path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" '
                        f'viewBox="0 0 {self.width} {self.height}">\n{defs}\n{body}\n</svg>\n', encoding="utf-8")
        return path


def header_pins(s, pts, pin=5.2, housing=True, horizontal=True):
    """Black header housing with gold square pins at the given centres."""
    if housing and pts:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        pad = pin * 0.95
        s.rect(min(xs) - pad, min(ys) - pad, max(xs) - min(xs) + 2 * pad, max(ys) - min(ys) + 2 * pad,
               fill="#1b1b1b", rx=1.5)
    for x, y in pts:
        s.rect(x - pin / 2, y - pin / 2, pin, pin, fill="#d4af37", stroke="#8a6d1f", sw=0.6)
        s.rect(x - pin / 5, y - pin / 5, pin / 2.5, pin / 2.5, fill="#7a5c12")
