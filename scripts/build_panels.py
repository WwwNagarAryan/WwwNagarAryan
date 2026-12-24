"""Draws the README's panels (assets/panels/*.svg) in the portfolio's theme.

    pip install fonttools brotli numpy contourpy
    python scripts/build_panels.py

Edit the words below and run it again. GitHub shows an SVG as a picture and
loads nothing from outside it, so each panel carries its own subset of the fonts.
"""
import base64, html, io, pathlib
import numpy as np
from contourpy import contour_generator
from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "panels"
OUT.mkdir(parents=True, exist_ok=True)

BG, TITLE, TEXT, MUTED = "#08090b", "#f8f8f8", "#ededed", "#b4bbc6"
VIOLET, VIOLET_LIT, RED, STEEL = "#7466ff", "#a79dff", "#ff5f5f", "#4e6f88"
HAIR, TICK = "rgba(228,236,244,.17)", "rgba(240,246,250,.72)"
W = 1000

FONTS = {"j": ("Jost", 400, "jost-400.woff2"), "i": ("Inter", 400, "inter-400.woff2"), "b": ("Inter", 600, "inter-600.woff2")}
TT = {k: TTFont(ROOT / "scripts" / "fonts" / f) for k, (_, _, f) in FONTS.items()}


def width(s, size, font, track=0.0):
    t = TT[font]
    cmap, hmtx = t.getBestCmap(), t["hmtx"]
    missing = [c for c in s if ord(c) not in cmap]
    assert not missing, f"{font} has no {missing}"
    return sum(hmtx[cmap[ord(c)]][0] for c in s) * size / t["head"].unitsPerEm + track * len(s)


class Panel:
    def __init__(self, name, height, label):
        self.name, self.h, self.label = name, height, label
        self.body, self.used = [], {}

    def add(self, s):
        self.body.append(s)

    def text(self, x, y, s, size=17, font="i", fill=TEXT, track=0.0, anchor="start", extra=""):
        self.used.setdefault(font, set()).update(s)
        fam, wt, _ = FONTS[font]
        self.add(f'<text x="{x}" y="{y}" font-family="{fam}" font-weight="{wt}" font-size="{size}" fill="{fill}" letter-spacing="{track}" text-anchor="{anchor}" {extra}>{html.escape(s)}</text>')
        return x + width(s, size, font, track)

    def para(self, x, y, s, w, size=17, lead=1.45, font="i", fill=TEXT):
        """Sets s in lines no wider than w; gives back the baseline after the last."""
        line = ""
        for word in s.split() + [None]:
            trial = f"{line} {word}".strip() if word else None
            if word is None or width(trial, size, font) > w:
                self.text(x, round(y, 1), line, size, font, fill)
                y += size * lead
                line = word or ""
            else:
                line = trial
        return y

    def label_(self, x, y, s, fill=MUTED, size=13, anchor="start"):
        return self.text(x, y, s.upper(), size, "b", fill, 1.4, anchor)

    def heading(self, x, y, s, size=46):
        return self.text(x, y, s.upper(), size, "j", TITLE, size * 0.07)

    def ruler(self, x, y, w, delay=0):
        d = "".join(f"M{x + i * 6} {y}v{9 if i % 8 == 0 else 5}" for i in range(int(w // 6) + 1))
        self.add(f'<path d="{d}" stroke="{TICK}" stroke-opacity=".5"/>')
        self.add(f'<rect class="run" x="{x}" y="{y - 1}" width="3" height="11" fill="{VIOLET}" style="--go:{w - 3}px;animation-delay:{delay}s"/>')

    def frame(self, inset=16, arm=16):
        a, r, b = inset, W - inset, self.h - inset
        self.add(f'<rect x="{a + .5}" y="{a + .5}" width="{r - a - 1}" height="{b - a - 1}" fill="none" stroke="{HAIR}"/>')
        self.add(f'<path d="M{a} {a + arm}V{a}h{arm}M{r - arm} {a}H{r}v{arm}M{r} {b - arm}V{b}h-{arm}M{a + arm} {b}H{a}v-{arm}" fill="none" stroke="{TICK}" stroke-width="2"/>')

    def stars(self, n, seed):
        rng = np.random.default_rng(seed)
        for x, y, o in zip(rng.uniform(0, W, n), rng.uniform(0, self.h, n), rng.uniform(.12, .55, n)):
            self.add(f'<rect x="{x:.0f}" y="{y:.0f}" width="1.3" height="1.3" fill="#fff" opacity="{o:.2f}"/>')

    def save(self):
        css = ""
        for k, chars in self.used.items():
            fam, wt, f = FONTS[k]
            font = TTFont(ROOT / "scripts" / "fonts" / f)
            opt = subset.Options()
            opt.flavor, opt.layout_features = "woff2", ["kern"]
            s = subset.Subsetter(opt)
            s.populate(text="".join(chars) + " ")
            s.subset(font)
            font.flavor = "woff2"
            buf = io.BytesIO()
            font.save(buf)
            css += f'@font-face{{font-family:{fam};font-weight:{wt};src:url(data:font/woff2;base64,{base64.b64encode(buf.getvalue()).decode()}) format("woff2")}}'
        css += ".run{animation:run 7s ease-in-out infinite alternate}@keyframes run{to{transform:translateX(var(--go))}}@media (prefers-reduced-motion:reduce){.run{animation:none}.spark{display:none}}"
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {self.h}" width="{W}" height="{self.h}" role="img" aria-label="{html.escape(self.label, True)}"><style>{css}</style><rect width="{W}" height="{self.h}" fill="{BG}"/>{"".join(self.body)}</svg>'
        (OUT / f"{self.name}.svg").write_text(svg, encoding="utf-8")
        print(f"{self.name}.svg  {len(svg) // 1024} KB")


# ---- the land: a loss surface, its contours, and sparks that really descend it

HILLS = [(-.9, -.1, .30, .26, 1.1), (.75, -.62, .34, .24, 1.0), (.95, .5, .28, .3, .9), (-.2, .78, .4, .22, .75),
         (.05, -.05, .26, .22, -1.15), (-.55, -.75, .3, .2, -.6), (.5, .28, .2, .24, -.75), (-.62, .45, .24, .22, -.55)]


def loss(x, y):
    z = .12 * (x * x + y * y) + .05 * np.sin(5 * x + 1) * np.cos(4 * y)
    for cx, cy, sx, sy, a in HILLS:
        z = z + a * np.exp(-((x - cx) ** 2 / (2 * sx * sx) + (y - cy) ** 2 / (2 * sy * sy)))
    return z


def descend(x, y, rate=.004, momentum=.9, steps=260):
    vx = vy = 0.0
    path = [(x, y)]
    for _ in range(steps):
        e = 1e-4
        gx = (loss(x + e, y) - loss(x - e, y)) / (2 * e)
        gy = (loss(x, y + e) - loss(x, y - e)) / (2 * e)
        vx, vy = momentum * vx - rate * gx, momentum * vy - rate * gy
        x, y = x + vx, y + vy
        path.append((x, y))
    return path[::4]


def land(p, x0, y0, w, h):
    xs, ys = np.linspace(-1.35, 1.35, 150), np.linspace(-1.1, 1.1, 120)
    X, Y = np.meshgrid(xs, ys)
    Z = loss(X, Y)
    px = lambda x: x0 + (x + 1.35) / 2.7 * w
    py = lambda y: y0 + (y + 1.1) / 2.2 * h
    gen = contour_generator(X, Y, Z)
    p.add(f'<defs><linearGradient id="fade"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".3" stop-color="#fff"/></linearGradient><mask id="m"><rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="url(#fade)"/></mask></defs><g mask="url(#m)" fill="none">')
    for lv in np.linspace(Z.min() + .04, Z.max() - .04, 24):
        colour = RED if lv > .5 else VIOLET if lv < -.28 else STEEL
        d = "".join("M" + "L".join(f"{px(a):.1f} {py(b):.1f}" for a, b in ln[::2]) for ln in gen.lines(lv) if len(ln) > 5)
        if d:
            p.add(f'<path d="{d}" stroke="{colour}" stroke-width="1.3" opacity=".8"/>')
    p.add("</g>")
    ends = set()
    for i, start in enumerate([(-.72, -.05), (.62, -.5), (.86, .4), (-.1, .62), (-.5, .2), (.3, -.6)]):
        pts = [(px(a), py(b)) for a, b in descend(*start)]
        d = "M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in pts)
        ends.add((round(pts[-1][0]), round(pts[-1][1])))
        dur, wait = 5 + i * .6, i * .8
        p.add(f'<path d="{d}" fill="none" stroke="#fff" stroke-opacity=".28" stroke-width="1.2"/>')
        p.add(f'<g class="spark"><circle r="9" fill="{VIOLET_LIT}" opacity=".25"/><circle r="3.4" fill="#fff"/><animateMotion path="{d}" dur="{dur}s" begin="-{wait}s" repeatCount="indefinite"/></g>')
    for x, y in ends:
        p.add(f'<circle cx="{x}" cy="{y}" r="9" fill="none" stroke="{VIOLET_LIT}" stroke-width="1.5"/>')


# ---- the panels

def about():
    p = Panel("about", 400, "Show your working. Most of what I build has to be trusted by someone who did not train it.")
    p.stars(70, 4)
    land(p, 470, 17, 513, 366)
    p.frame()
    p.heading(48, 88, "Show your", 46)
    p.heading(48, 142, "working.", 46)
    p.ruler(48, 166, 384)
    y = p.para(48, 210, "Most of what I build has to be trusted by someone who did not train it. They should be able to see why it said what it said.", 400, 18, 1.5, "b", TITLE)
    p.para(48, y + 12, "Final-year Computer Science undergraduate in Jaipur, working on explainable machine learning and agentic AI.", 400, 17, 1.5, "i", MUTED)
    p.save()


def project(slug, title, status, summary, columns, figures, delay):
    p = Panel(slug, 476, f"{title}. {summary}")
    p.stars(60, len(title) * 7)
    p.frame()
    end = p.heading(48, 92, title, 46)
    w = width(status.upper(), 13, "b", 1.4) + 20
    p.add(f'<rect x="{end + 14:.1f}" y="66" width="{w:.1f}" height="26" fill="{VIOLET}" fill-opacity=".14" stroke="{VIOLET}"/>')
    p.label_(end + 24, 84, status, VIOLET_LIT)
    p.para(560, 70, summary, 392, 17, 1.4, "i", MUTED)
    x = 48
    for i, (head, body) in enumerate(columns):
        cw = 280
        p.ruler(x, 136, cw - 4, delay + i * -1.7)
        p.text(x, 174, head.upper(), 18, "j", TITLE, 1)
        last = p.para(x, 204, body, cw, 16, 1.45)
        assert last < 356, (slug, head, last)
        x += 312
    n = len(figures)
    bw = (904 - 14 * (n - 1)) / n
    for i, (v, lab) in enumerate(figures):
        bx = 48 + i * (bw + 14)
        p.add(f'<rect x="{bx + .5:.1f}" y="352.5" width="{bw - 1:.1f}" height="80" fill="#101114" stroke="{HAIR}"/>')
        p.text(round(bx + 16, 1), 390, v, 30, "j", TITLE, .6)
        assert width(lab, 14, "i") < bw - 28, lab
        p.text(round(bx + 16, 1), 416, lab, 14, "i", MUTED)
    p.save()


def broke():
    stories = [
        ("Port leak", "Detector Study", "It leaned on port numbers and caught only 21% of attacks on unseen days.", "Removed the port and retrained. Recall rose from 0.21 to 0.58."),
        ("Guard bypass", "Synarq", "A column name could slip past the injection guard by changing its letter case.", "Names now match in any letter case, and tests cover it."),
        ("Fake company", "FraudLens", "The web check found 5 loose matches for a company that doesn't exist.", "Now a result counts only if the exact name is in its title or text."),
        ("Misleading score", "Detector Study", "92% of botnet traffic flagged looked solved. It had caught 13 of 337 attacks.", "Withdrew the claim. Results now show attacks caught."),
    ]
    p = Panel("what-broke", 590, "What broke. " + " ".join(f"{t}: {a} {b}" for t, _, a, b in stories))
    p.stars(70, 9)
    p.frame()
    p.heading(48, 88, "What broke.", 46)
    p.text(952, 86, "What failed, and what I changed.", 17, "i", MUTED, 0, "end")
    for i, (t, where, bad, good) in enumerate(stories):
        x, y = 48 + (i % 2) * 468, 118 + (i // 2) * 226
        p.ruler(x, y, 432, -i * 1.3)
        p.text(x, y + 46, t.upper(), 22, "j", TITLE, 1.3)
        p.label_(x + 436, y + 44, where, MUTED, 12, "end")
        for top, colour, s in ((y + 82, RED, bad), (y + 146, VIOLET_LIT, good)):
            p.add(f'<rect x="{x}" y="{top - 14}" width="3" height="42" fill="{colour}"/>')
            assert p.para(x + 18, top, s, 414, 17, 1.45) < top + 52, s
    p.save()


def skills():
    cols = [
        ("Data", ["Python", "SQL", "Pandas", "NumPy", "DuckDB", "Data cleaning & EDA"]),
        ("Machine learning", ["Scikit-learn", "XGBoost", "LightGBM", "PyTorch", "SHAP", "NLP: TF-IDF, NLTK"]),
        ("Evaluation", ["Hypothesis testing", "FDR correction", "Held-out replication", "Leakage detection", "Cross-dataset tests", "Benchmarking"]),
        ("LLMs & agents", ["LangChain", "LLM APIs", "Multi-agent systems", "MCP", "Prompt engineering", "Local LLMs"]),
        ("Engineering", ["FastAPI", "REST APIs", "pytest", "Git & GitHub", "Vercel & Render", "Upstash Redis"]),
    ]
    p = Panel("skills", 376, "Skills. " + " ".join(f"{h}: {', '.join(s)}." for h, s in cols))
    p.stars(60, 12)
    p.frame()
    p.heading(48, 88, "Skills", 46)
    for i, (head, items) in enumerate(cols):
        x = 48 + i * 184
        p.ruler(x, 118, 162, -i * 1.1)
        p.text(x, 156, head.upper(), 16, "j", TITLE, .8)
        for k, s in enumerate(items):
            assert width(s, 16, "i") < 172, s
            p.text(x, 186 + k * 27, s, 16, "i", MUTED)
    p.save()


def path_():
    rows = [
        ("May - July 2026", "Agentic AI Intern", "Grras Solutions, Jaipur", "10 AI agents built with Python and LangChain"),
        ("April - July 2025", "Data Analyst Intern", "Rama Innovation", "SalesPy, a sales dashboard with anomaly checks"),
        ("2026", "ML Specialization", "Stanford Online & DeepLearning.AI", "2 of 3 courses finished"),
        ("2023 - 2027", "B.Tech, Computer Science", "Global Institute of Technology, Jaipur", "Final year"),
    ]
    p = Panel("path", 456, "Where I learned it. " + " ".join(", ".join(r) + "." for r in rows))
    p.stars(60, 15)
    p.frame()
    p.heading(48, 88, "Where I learned it", 46)
    p.ruler(48, 118, 904)
    for i, (when, what, org, note) in enumerate(rows):
        y = 170 + i * 74
        if i:
            p.add(f'<path d="M48 {y - 37.5}H952" stroke="{HAIR}"/>')
        p.text(48, y, when, 16, "i", VIOLET_LIT)
        p.text(218, y, what.upper(), 21, "j", TITLE, 1.1)
        p.text(218, y + 22, org, 15, "i", MUTED)
        assert width(note, 16, "i") < 380
        p.text(952, y, note, 16, "i", TEXT, 0, "end")
    p.save()


def button(name, s, solid=False):
    w = round(width(s.upper(), 14, "b", 1.5) + 48)
    fam, wt, f = FONTS["b"]
    p = Panel(name, 46, s)
    p.text(24, 28, s.upper(), 14, "b", TITLE, 1.5)
    p.save()
    file = OUT / f"{name}.svg"
    svg = file.read_text(encoding="utf-8").replace(f'viewBox="0 0 {W} 46" width="{W}"', f'viewBox="0 0 {w} 46" width="{w}"')
    fill = "#3a2566" if solid else "#120a22"
    edge = VIOLET_LIT if solid else "#5a5470"
    svg = svg.replace(f'<rect width="{W}" height="46" fill="{BG}"/>', f'<rect x="1" y="1" width="{w - 2}" height="44" fill="{fill}" stroke="{edge}" stroke-width="2"/>')
    file.write_text(svg, encoding="utf-8")


about()
project("synarq", "Synarq", "Live", "A calibrated data science engine. Every conclusion is graded by its evidence, and every grade is measured.", [
    ("The problem", "Most analyses hand you a conclusion and leave you to guess how much evidence is behind it."),
    ("What I built", "Six checks per claim, then one of five grades, from Established to Abstain. Fixed rules set the grade. No AI model can change it."),
    ("The evidence", "On 30 pre-registered P-Bench tasks, it never gave Established where the expert answer disagreed. Only 2 of the 30 earned that grade."),
], [("2,950", "Synthetic datasets"), ("30", "Stanford P-Bench tasks"), ("2,249", "Automated tests"), ("250", "Logged design decisions")], 0)
project("fraudlens", "FraudLens", "Live", "An explainable ML system that spots scam job listings and says why.", [
    ("The problem", "Fake job listings are rare, and they copy the real ones closely. Accuracy alone hides both kinds of mistake."),
    ("What I built", "Five algorithms compared on fraud-class F1. SHAP finds what moved a prediction, and an LLM puts it in a sentence a person can read."),
    ("The evidence", "LinearSVC beat XGBoost narrowly on F1, 0.845 to 0.844, but caught more fraud: 87% against 77%."),
], [("0.845", "Fraud-class F1"), ("87%", "Of fake listings caught"), ("82%", "Of flagged ones are fake"), ("17,880", "Job postings")], -2)
project("kuberis", "Kuberis", "Live", "An AI business intelligence agent. Give it a spreadsheet and ask it questions in plain English.", [
    ("The problem", "Between a spreadsheet and an answer there is usually a person who knows Pandas, and that person is busy."),
    ("What I built", "A Pandas pipeline that works out what the columns mean, with a LangChain and Llama 3.3 70B engine on top to answer from your data."),
    ("The evidence", "Built on my own during an internship at Grras Solutions. FastAPI, a custom JS frontend, deployed on Render."),
], [("10+", "KPIs computed, no schema given"), ("8+", "Kinds of question answered")], -4)
broke()
skills()
path_()
button("btn-portfolio", "Enter the portfolio", True)
button("btn-linkedin", "LinkedIn")
button("btn-email", "Email")
button("btn-resume", "Résumé")
