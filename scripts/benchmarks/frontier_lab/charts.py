"""Static SVG charts (light and dark) for the README.

Reads results/headline.json and results/search_sample/summary.json. Every mark carries a
printed value, so no chart relies on color alone.

    python scripts/benchmarks/frontier_lab/charts.py .
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(sys.argv[1])
H = json.loads((OUT / "results/headline.json").read_text())
MODELS = list(H["models"])
CH = OUT / "charts"
CH.mkdir(exist_ok=True)

THEMES = {
    "light": {
        "bg": "#ffffff", "ink": "#191919", "ink2": "#666666", "grid": "#e7e7e7",
        "series": ["#257de0", "#f47230", "#00b894"],
        "good": "#0aac23", "bad": "#dc3c3d", "serious": "#f18a59", "neutral": "#9c9c9c", "faint": "#d6d6d6",
    },
    "dark": {
        "bg": "#191919", "ink": "#efefef", "ink2": "#9c9c9c", "grid": "#303030",
        "series": ["#338ced", "#e76624", "#00a888"],
        "good": "#0aac23", "bad": "#dc3c3d", "serious": "#f18a59", "neutral": "#6b6b6b", "faint": "#3a3a3a",
    },
}
FONT = "font-family=\"-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif\""


class Svg:
    def __init__(self, w: int, h: int, t: dict, title: str):
        self.w, self.h, self.t = w, h, t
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
        self.parts.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{w}"/>')

    def bar(self, x, y, w, h, fill, r=4):
        # rounded data end on the right, square at the baseline
        w = max(w, 0.0)
        r = min(r, w, h / 2)
        self.parts.append(
            f'<path d="M{x:.1f},{y:.1f} h{w - r:.1f} a{r},{r} 0 0 1 {r},{r} v{h - 2 * r:.1f} '
            f'a{r},{r} 0 0 1 {-r},{r} h{-(w - r):.1f} z" fill="{fill}"/>'
        )

    def rect(self, x, y, w, h, fill):
        self.parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{h:.1f}" fill="{fill}"/>')

    def circle(self, x, y, r, fill, stroke=None, sw=2):
        s = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}"{s}/>')

    def save(self, name: str):
        self.parts.append("</svg>")
        (CH / name).write_text("\n".join(self.parts) + "\n")


def pct(x: float) -> str:
    return f"{100 * x:.1f}"


def legend(svg: Svg, x: float, y: float, entries: list[tuple[str, str]]):
    for label, color in entries:
        svg.rect(x, y - 10, 12, 12, color)
        svg.text(x + 18, y, label, 12, svg.t["ink2"])
        x += 26 + 7.2 * len(label)


def axis(svg: Svg, x0, x1, top, bottom, ticks=(0, 25, 50, 75, 100), lo=0, hi=100):
    for v in ticks:
        x = x0 + (v - lo) / (hi - lo) * (x1 - x0)
        svg.line(x, top, x, bottom, svg.t["grid"])
        svg.text(x, bottom + 16, str(v), 11, svg.t["ink2"], "middle")


def headline(theme: str):
    t = THEMES[theme]
    svg = Svg(820, 250, t, "Statute score and case-law score by model, out of 100")
    svg.text(24, 32, "How well AI models know US law, without looking it up", 16, weight=600)
    svg.text(24, 52, "Score out of 100. The thin line on each bar shows how much the score could move by chance", 12, t["ink2"])
    panels = [("Statute score (1,112 questions)", "composite", "composite_ci", 150),
              ("Case-law score (290 questions)", "caselaw", "caselaw_ci", 500)]
    for title, key, cik, x0 in panels:
        x1 = x0 + 290
        top, rowh = 92, 40
        svg.text(x0, 80, title, 12, t["ink2"], weight=600)
        axis(svg, x0, x1, top - 6, top + rowh * 3)
        for i, m in enumerate(MODELS):
            v = H["models"][m]
            y = top + i * rowh + 8
            if x0 == 150:
                svg.text(x0 - 12, y + 15, v["name"], 13, anchor="end")
            sc = lambda p: x0 + p * (x1 - x0)  # noqa: E731
            svg.bar(x0, y, sc(v[key]) - x0, 22, t["series"][i])
            lo, hi = v[cik]
            svg.line(sc(lo), y + 11, sc(hi), y + 11, t["ink"], 1.5)
            svg.line(sc(lo), y + 6, sc(lo), y + 16, t["ink"], 1.5)
            svg.line(sc(hi), y + 6, sc(hi), y + 16, t["ink"], 1.5)
            svg.text(sc(hi) + 6, y + 15, pct(v[key]), 12, weight=600)
    svg.save(f"headline-{theme}.svg")


TASK_LABELS = {
    "A1_locate": "A1 Find the law", "A2_quote": "A2 Quote the law", "A3_pinpoint": "A3 Find the part",
    "A4_currency": "A4 Know what changed", "A5_verify": "A5 Check the quotes", "C_status": "C Real or not?",
    "K1_exists": "K1 Is the case real?", "K2_identify": "K2 Who decided it?", "K3_cite": "K3 Give the citation",
}


def tasks(theme: str):
    t = THEMES[theme]
    rows = list(TASK_LABELS)
    bh, gap, group = 9, 2, 3 * 9 + 2 * 2 + 16
    top = 96
    h = top + group * len(rows) + 40 + 40
    svg = Svg(820, h, t, "Score on each kind of question, out of 100")
    svg.text(24, 32, "Score on each kind of question", 16, weight=600)
    svg.text(24, 52, "Percent of answers that were right. Saying I don't know counts as not right", 12, t["ink2"])
    legend(svg, 24, 78, [(H["models"][m]["name"], t["series"][i]) for i, m in enumerate(MODELS)])
    x0, x1 = 200, 760
    y = top
    bottom = top + group * len(rows) + 20
    axis(svg, x0, x1, top - 4, bottom)
    for r, task in enumerate(rows):
        if task == "K1_exists":
            svg.line(24, y - 2, x1 + 30, y - 2, t["ink2"], 0.75)
            svg.text(24, y + 12, "Case law", 11, t["ink2"], weight=600)
            y += 18
        svg.text(x0 - 12, y + 19, TASK_LABELS[task], 12, anchor="end")
        for i, m in enumerate(MODELS):
            v = H["models"][m]["tasks"][task]
            yy = y + i * (bh + gap)
            svg.bar(x0, yy, v * (x1 - x0), bh, t["series"][i], 3)
            svg.text(x0 + v * (x1 - x0) + 5, yy + 8.5, pct(v), 10, t["ink2"])
        y += group
    svg.save(f"tasks-{theme}.svg")


def stacked(theme: str, name: str, title: str, sub: str, key: str, segs: list[tuple[str, str, str, str]]):
    t = THEMES[theme]
    svg = Svg(820, 220, t, title)
    svg.text(24, 32, title, 16, weight=600)
    svg.text(24, 52, sub, 12, t["ink2"])
    legend(svg, 24, 80, [(lab, t[c]) for _, lab, c, _ in segs])
    x0, x1, top = 170, 790, 100
    for i, m in enumerate(MODELS):
        v = H["models"][m][key]
        y = top + i * 36
        svg.text(x0 - 12, y + 17, H["models"][m]["name"], 13, anchor="end")
        x = x0
        for k, _lab, c, txt in segs:
            w = v[k] * (x1 - x0)
            if w <= 0:
                continue
            svg.rect(x, y, w - 2 if w > 2 else w, 24, t[c])
            if w > 30:
                svg.text(x + w / 2 - 1, y + 16.5, pct(v[k]), 11, txt, "middle", 600)
            x += w
    svg.save(f"{name}-{theme}.svg")


S = json.loads((OUT / "results/search_sample/summary.json").read_text())


def search(theme: str):
    t = THEMES[theme]
    n = S["questions"]
    svg = Svg(820, 236, t, "Share of answers right, with and without web search")
    svg.text(24, 32, "With web search turned on, the gaps nearly disappear", 16, weight=600)
    svg.text(24, 52, f"Percent right on the same {n} questions. Hollow dot: no search (main test). Solid dot: the company's own web search", 12, t["ink2"])
    svg.circle(30, 76, 5, t["bg"], t["ink2"])
    svg.text(42, 80, "no search", 12, t["ink2"])
    svg.circle(130, 76, 5, t["ink2"])
    svg.text(142, 80, "with web search", 12, t["ink2"])
    x0, x1, top = 170, 760, 104
    axis(svg, x0, x1, top - 8, top + 3 * 34)
    sc = lambda p: x0 + p / 100 * (x1 - x0)  # noqa: E731
    for i, m in enumerate(MODELS):
        name = H["models"][m]["name"]
        v = S["models"][name]
        off, on = v["closed_book_same_questions"]["percent"], v["with_search"]["percent"]
        y = top + i * 34 + 12
        c = t["series"][i]
        svg.text(x0 - 12, y + 4.5, name, 13, anchor="end")
        svg.line(sc(off), y, sc(on), y, c, 2)
        svg.circle(sc(off), y, 6, t["bg"], c, 2.5)
        svg.circle(sc(on), y, 6, c)
        svg.text(sc(off) - 11, y + 4.5, f"{off:.1f}", 11, t["ink2"], "end")
        svg.text(sc(on) - 11, y - 9, f"{on:.1f}", 11, t["ink"], "middle", 600)
    svg.save(f"search-{theme}.svg")


def overview(theme: str):
    """Top-of-README overview: both tests from memory, and the second test with web search."""
    t = THEMES[theme]
    hard = json.loads((OUT / "hard-to-look-up/results/headline.json").read_text())["models"]
    svg = Svg(980, 400, t, "Both tests at a glance: scores from memory and with web search")
    svg.text(32, 42, "Both tests at a glance", 20, weight=600)
    svg.text(32, 66, "Score out of 100. Every answer graded by fixed rules against an official source", 14, t["ink2"])
    first, second = t["series"][0], t["series"][1]
    lx0, lx1, rx0, rx1, top = 200, 500, 640, 900, 110
    svg.text(32, 102, "From memory", 16, weight=600)
    svg.text(rx0, 102, "With web search (second test)", 16, weight=600)
    for i, m in enumerate(MODELS):
        y = top + i * 76
        svg.text(lx0 - 14, y + 32, H["models"][m]["name"], 16, anchor="end")
        rows = ((H["models"][m]["composite"] * 100, first), (hard[m]["closed_book"]["score"], second))
        for j, (v, c) in enumerate(rows):
            yy = y + 8 + j * 26
            svg.bar(lx0, yy, v / 100 * (lx1 - lx0), 22, c, 4)
            svg.text(lx0 + v / 100 * (lx1 - lx0) + 8, yy + 16, f"{v:.1f}", 14, weight=600)
        v = hard[m]["search"]["score"]
        svg.bar(rx0, y + 21, v / 100 * (rx1 - rx0), 22, second, 4)
        svg.text(rx0 + v / 100 * (rx1 - rx0) + 8, y + 37, f"{v:.1f}", 14, weight=600)
    ly = top + 3 * 76 + 18
    svg.rect(32, ly - 11, 12, 12, first)
    svg.text(50, ly, "First test: the law as it reads today (statute score)", 13, t["ink2"])
    svg.rect(430, ly - 11, 12, 12, second)
    svg.text(448, ly, "Second test: questions that are hard to look up", 13, t["ink2"])
    svg.save(f"overview-{theme}.svg")


def share():
    """1200x630 image for link previews, light theme: both tests from memory, and the second test with search."""
    t = THEMES["light"]
    hard = json.loads((OUT / "hard-to-look-up/results/headline.json").read_text())["models"]
    svg = Svg(1200, 630, t, "How well do AI models know US law? Two tests, from memory and with web search")
    svg.parts[-1] = f'<rect width="1200" height="630" fill="{t["bg"]}"/>'
    svg.text(60, 92, "How well do AI models know US law?", 46, weight=700)
    svg.text(60, 136, "Two tests, 2,152 questions, graded by fixed rules against official sources", 22, t["ink2"])
    first, second = t["series"][0], t["series"][1]
    lx0, lx1, rx0, rx1, top = 250, 600, 760, 1080, 218
    svg.text(60, 196, "From memory", 24, weight=600)
    svg.text(rx0, 196, "With web search (second test)", 24, weight=600)
    for i, m in enumerate(MODELS):
        y = top + i * 92
        svg.text(lx0 - 16, y + 38, H["models"][m]["name"], 22, anchor="end")
        rows = ((H["models"][m]["composite"] * 100, first), (hard[m]["closed_book"]["score"], second))
        for j, (v, c) in enumerate(rows):
            yy = y + 8 + j * 32
            svg.bar(lx0, yy, v / 100 * (lx1 - lx0), 26, c, 6)
            svg.text(lx0 + v / 100 * (lx1 - lx0) + 10, yy + 21, f"{v:.1f}", 20, weight=700)
        v = hard[m]["search"]["score"]
        svg.bar(rx0, y + 24, v / 100 * (rx1 - rx0), 26, second, 6)
        svg.text(rx0 + v / 100 * (rx1 - rx0) + 10, y + 45, f"{v:.1f}", 20, weight=700)
    ly = top + 3 * 92 + 12
    svg.rect(60, ly - 14, 16, 16, first)
    svg.text(84, ly, "First test: the law as it reads today (statute score)", 18, t["ink2"])
    svg.rect(600, ly - 14, 16, 16, second)
    svg.text(624, ly, "Second test: questions that are hard to look up", 18, t["ink2"])
    svg.line(60, 548, 1140, 548, t["grid"])
    svg.text(60, 590, "Scores out of 100. All answers from November 30, 2026", 20, t["ink2"])
    svg.text(1140, 590, "Vaquill frontier legal benchmark", 20, t["ink"], "end", 600)
    svg.save("share.svg")


def contamination(theme: str):
    t = THEMES[theme]
    svg = Svg(820, 230, t, "Statute score on public and secret questions")
    svg.text(24, 32, "No sign the models had seen our questions before", 16, weight=600)
    svg.text(24, 52, "A model trained on our 997 public questions would score higher on them (hollow dot) than on the 405 secret ones (solid dot)", 12, t["ink2"])
    svg.circle(30, 76, 5, t["bg"], t["ink2"])
    svg.text(42, 80, "public questions", 12, t["ink2"])
    svg.circle(170, 76, 5, t["ink2"])
    svg.text(182, 80, "secret questions", 12, t["ink2"])
    x0, x1, lo, hi, top = 170, 760, 30, 80, 104
    axis(svg, x0, x1, top - 8, top + 3 * 34, ticks=(30, 40, 50, 60, 70, 80), lo=lo, hi=hi)
    sc = lambda p: x0 + (100 * p - lo) / (hi - lo) * (x1 - x0)  # noqa: E731
    for i, m in enumerate(MODELS):
        v = H["models"][m]
        y = top + i * 34 + 12
        c = t["series"][i]
        svg.text(x0 - 12, y + 4.5, v["name"], 13, anchor="end")
        svg.line(sc(v["public"]), y, sc(v["held_out"]), y, c, 2)
        svg.circle(sc(v["public"]), y, 6, t["bg"], c, 2.5)
        svg.circle(sc(v["held_out"]), y, 6, c)
        svg.text(sc(v["public"]) - 11, y + 4.5, pct(v["public"]), 11, t["ink2"], "end")
        svg.text(sc(v["held_out"]) + 11, y + 4.5, pct(v["held_out"]), 11, t["ink2"])
    svg.save(f"contamination-{theme}.svg")


for th in THEMES:
    headline(th)
    tasks(th)
    white, dark = "#ffffff", "#0b0b0b"
    stacked(th, "answer-mix", "Right, wrong, or I don't know",
            "All 3,333 answers to statute questions per model. Other means the answer could not be read",
            "mix", [("PASS", "right", "good", dark), ("FAIL", "wrong", "bad", white),
                    ("ABSTAIN", "I don't know", "neutral", white), ("OTHER", "other", "faint", dark)])
    stacked(th, "currency", "Regulations changed since 2025: today's number, or the old one?",
            "The number that changed was blanked out, and the model had to fill it in. 231 answers per model",
            "a4", [("PASS", "today's number", "good", dark), ("STALE", "the old number", "serious", dark),
                   ("OTHER_WRONG", "another wrong number", "bad", white), ("ABSTAIN", "I don't know", "neutral", white)])
    contamination(th)
    search(th)
    overview(th)
share()
print(sorted(p.name for p in CH.iterdir()))
