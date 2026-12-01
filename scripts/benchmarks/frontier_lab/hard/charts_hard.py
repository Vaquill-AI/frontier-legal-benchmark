"""Static SVG charts (light and dark) for the hard-to-look-up test.

Reads hard-to-look-up/results/headline.json and writes charts/hard-*.svg. Same look as the
first test's charts.py. Every mark carries a printed value, so no chart relies on color alone.

    python scripts/benchmarks/frontier_lab/hard/charts_hard.py .
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
H = json.loads((ROOT / "hard-to-look-up/results/headline.json").read_text())
ORDER = ["anthropic/claude-fable-5-2", "openai/gpt-6.2-astra", "google/gemini-4-carbon"]
CH = ROOT / "charts"
CH.mkdir(exist_ok=True)

THEMES = {
    "light": {
        "bg": "#ffffff", "ink": "#191919", "ink2": "#666666", "grid": "#e7e7e7",
        "series": ["#257de0", "#f47230", "#00b894"],
        "good": "#0aac23", "bad": "#dc3c3d", "neutral": "#9c9c9c",
    },
    "dark": {
        "bg": "#191919", "ink": "#efefef", "ink2": "#9c9c9c", "grid": "#303030",
        "series": ["#338ced", "#e76624", "#00a888"],
        "good": "#0aac23", "bad": "#dc3c3d", "neutral": "#6b6b6b",
    },
}
FONT = "font-family=\"-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif\""

KIND_LABELS = {
    "P_past": "What the law said before",
    "H3_publaw": "Which federal law changed it",
    "H4_frdoc": "Which federal rule changed it",
    "H5_stateact": "Which state law changed it",
    "H6_register": "State register facts",
    "H7_overruled": "Which case overruled it",
    "H9_agency": "Agency decisions",
}


class Svg:
    def __init__(self, w: int, h: int, t: dict, title: str):
        self.t = t
        self.parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{escape(title)}" {FONT}>',
            f"<title>{escape(title)}</title>",
            f'<rect width="{w}" height="{h}" rx="8" fill="{t["bg"]}"/>',
        ]

    def text(self, x, y, s, size=13, fill=None, anchor="start", weight=400):
        fill = fill or self.t["ink"]
        self.parts.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{escape(s)}</text>'
        )

    def line(self, x1, y1, x2, y2, stroke, w=1):
        self.parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{w}"/>'
        )

    def bar(self, x, y, w, h, fill, r=4):
        w = max(w, 0.0)
        r = min(r, w, h / 2)
        self.parts.append(
            f'<path d="M{x:.1f},{y:.1f} h{w - r:.1f} a{r},{r} 0 0 1 {r},{r} v{h - 2 * r:.1f} '
            f'a{r},{r} 0 0 1 {-r},{r} h{-(w - r):.1f} z" fill="{fill}"/>'
        )

    def rect(self, x, y, w, h, fill):
        self.parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{h:.1f}" fill="{fill}"/>'
        )

    def save(self, name: str):
        self.parts.append("</svg>")
        (CH / name).write_text("\n".join(self.parts) + "\n")


def legend(svg: Svg, x: float, y: float, entries: list[tuple[str, str]]):
    for label, color in entries:
        svg.rect(x, y - 10, 12, 12, color)
        svg.text(x + 18, y, label, 12, svg.t["ink2"])
        x += 26 + 7.2 * len(label)


def axis(svg: Svg, x0, x1, top, bottom, ticks=(0, 25, 50, 75, 100)):
    for v in ticks:
        x = x0 + v / 100 * (x1 - x0)
        svg.line(x, top, x, bottom, svg.t["grid"])
        svg.text(x, bottom + 16, str(v), 11, svg.t["ink2"], "middle")


def headline(theme: str):
    t = THEMES[theme]
    svg = Svg(820, 250, t, "Hard-to-look-up test: score by model, closed book and with web search")
    svg.text(24, 32, "Questions chosen to be hard to look up", 16, weight=600)
    svg.text(24, 52, "Score out of 100. The thin line on each bar shows how much the score could move by chance", 12, t["ink2"])
    panels = [("From memory (750 questions)", "closed_book", 150),
              ("With web search (300 questions)", "search", 500)]
    for title, key, x0 in panels:
        x1 = x0 + 270
        top, rowh = 92, 40
        svg.text(x0, 80, title, 12, t["ink2"], weight=600)
        axis(svg, x0, x1, top - 6, top + rowh * 3)
        sc = lambda p: x0 + p / 100 * (x1 - x0)  # noqa: E731
        for i, m in enumerate(ORDER):
            v = H["models"][m]
            y = top + i * rowh + 8
            if x0 == 150:
                svg.text(x0 - 12, y + 15, v["name"], 13, anchor="end")
            s = v[key]
            svg.bar(x0, y, sc(s["score"]) - x0, 22, t["series"][i])
            lo, hi = s["range"]
            for a, b, c, d in ((lo, 11, hi, 11), (lo, 6, lo, 16), (hi, 6, hi, 16)):
                svg.line(sc(a), y + b, sc(c), y + d, t["ink"], 1.5)
            if s["score"] > 90:
                svg.text(sc(lo) - 6, y + 15, f"{s['score']:.1f}", 12, "#ffffff", "end", 600)
            else:
                svg.text(sc(hi) + 6, y + 15, f"{s['score']:.1f}", 12, weight=600)
    svg.save(f"hard-headline-{theme}.svg")


def kinds(theme: str):
    t = THEMES[theme]
    rows = H["kinds"]
    bh, gap, group = 9, 2, 3 * 9 + 2 * 2 + 16
    top = 96
    h = top + group * len(rows) + 50
    svg = Svg(820, h, t, "Hard-to-look-up test from memory: score on each kind of question")
    svg.text(24, 32, "From memory, by kind of question", 16, weight=600)
    svg.text(24, 52, "Percent of answers that were right. Saying I don't know counts as not right", 12, t["ink2"])
    legend(svg, 24, 78, [(H["models"][m]["name"], t["series"][i]) for i, m in enumerate(ORDER)])
    x0, x1 = 220, 760
    bottom = top + group * len(rows) + 10
    axis(svg, x0, x1, top - 4, bottom)
    y = top
    for k in rows:
        svg.text(x0 - 12, y + 19, KIND_LABELS[k], 12, anchor="end")
        for i, m in enumerate(ORDER):
            v = H["models"][m]["closed_book"]["by_kind"][k]
            yy = y + i * (bh + gap)
            svg.bar(x0, yy, v / 100 * (x1 - x0), bh, t["series"][i], 3)
            svg.text(x0 + v / 100 * (x1 - x0) + 5, yy + 8.5, f"{v:.1f}", 10, t["ink2"])
        y += group
    svg.save(f"hard-kinds-{theme}.svg")


def answer_mix(theme: str):
    t = THEMES[theme]
    title = "From memory: right, wrong, or I don't know"
    svg = Svg(820, 220, t, title)
    svg.text(24, 32, title, 16, weight=600)
    svg.text(24, 52, "Share of all 2,250 answers per model (750 questions, each asked 3 times)", 12, t["ink2"])
    segs = [("right", "Right", "good", "#191919"), ("wrong", "Wrong", "bad", "#ffffff"),
            ("dont_know", "I don't know", "neutral", "#ffffff")]
    legend(svg, 24, 80, [(lab, t[c]) for _, lab, c, _ in segs])
    x0, x1, top = 170, 790, 100
    for i, m in enumerate(ORDER):
        v = H["models"][m]["closed_book"]
        y = top + i * 36
        svg.text(x0 - 12, y + 17, H["models"][m]["name"], 13, anchor="end")
        x = x0
        for k, _lab, c, txt in segs:
            w = v[k] / 100 * (x1 - x0)
            if w <= 0:
                continue
            svg.rect(x, y, w - 2 if w > 2 else w, 24, t[c])
            if w > 30:
                svg.text(x + w / 2 - 1, y + 16.5, f"{v[k]:.1f}", 11, txt, "middle", 600)
            x += w
    svg.save(f"hard-answer-mix-{theme}.svg")


for th in THEMES:
    headline(th)
    kinds(th)
    answer_mix(th)
print(sorted(p.name for p in CH.glob("hard-*")))
