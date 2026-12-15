import json
import math
import os
import random
import subprocess
import sys
import urllib.request
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ART = json.loads((ROOT / "assets/art.json").read_text(encoding="utf-8"))
OUT = ROOT / "cards"

W, PAD = 840, 40
BG, INK, DIM, LINE, RED = "#0a0a09", "#e9e6df", "#8a877f", "#24231f", "#d0120c"
FIGURE = [None, "#1b1a18", "#2a2926", "#393733", "#4b4843", "#615d56", "#a39f96", "#cfcbc3", "#f4f2ec"]
BAT = {1: "#2a2926", 2: "#55524b", 3: "#97938a", 5: INK, 9: RED}
MASK = {"d": "#292824", "r": RED, "w": "#f4f2ec"}
YEAR = {"NONE": "#171614", "FIRST_QUARTILE": "#45433e", "SECOND_QUARTILE": "#77736a",
        "THIRD_QUARTILE": "#aeaaa0", "FOURTH_QUARTILE": "#f4f2ec"}

CSS = """
text{font-family:M,ui-monospace,Menlo,Consolas,monospace}
.i{animation:i .5s ease-out backwards}
.u{animation:u .9s cubic-bezier(.2,.7,.1,1) backwards}
@keyframes i{from{opacity:0}}
@keyframes u{from{opacity:0;transform:translateY(14px)}}
@media(prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def calendar():
    query = ("query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{"
             "totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}}}}")
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": query, "variables": {"login": CFG["login"]}}).encode(),
            headers={"Authorization": f"Bearer {token}", "User-Agent": "profile-cards"})
        with urllib.request.urlopen(req, timeout=30) as r:
            res = json.load(r)
    else:
        res = json.loads(subprocess.run(
            ["gh", "api", "graphql", "-f", "query=" + query, "-f", "login=" + CFG["login"]],
            capture_output=True, check=True, encoding="utf-8").stdout)
    if res.get("errors"):
        sys.exit(json.dumps(res["errors"]))
    return res["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def after(sec):
    return f' style="animation-delay:{sec:.2f}s"'


def serif(x, y, s, size, fill=INK, italic=False, cls="", delay=None, end=False):
    font = ART["italic" if italic else "serif"]
    k, pen, parts = size / 1000, 0, []
    for ch in s:
        if ch == " ":
            pen += 170
            continue
        adv, d = font[ch]
        parts.append(f'<path transform="translate({pen})" d="{d}"/>')
        pen += adv
    if end:
        x -= pen * k
    c = f' class="{cls}"' if cls else ""
    st = after(delay) if delay is not None else ""
    return f'<g{c}{st}><g fill="{fill}" transform="translate({x:.1f} {y:.1f}) scale({k:.4f})">{"".join(parts)}</g></g>'


def mono(x, y, s, size=12, fill=DIM, anchor="", cls="", delay=None):
    a = f' text-anchor="{anchor}"' if anchor else ""
    c = f' class="{cls}"' if cls else ""
    st = after(delay) if delay is not None else ""
    return f'<text{c}{st} x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}"{a}>{escape(s)}</text>'


def arrow(x, y, fill=DIM):
    return f'<path d="M{x} {y}l7-7m-6 0h6v6" fill="none" stroke="{fill}" stroke-width="1.2"/>'


def rule(x1, x2, y=.5):
    return f'<path d="M{x1} {y}H{x2}" stroke="{LINE}"/>'


def squares(groups, gap):
    """groups: {(delay, colour): [(x, y, w, h), ...]}"""
    out = ""
    for (delay, colour), cells in sorted(groups.items()):
        d = "".join(f"M{x:.2f} {y:.2f}h{w-gap:.2f}v{h-gap:.2f}h-{w-gap:.2f}z" for x, y, w, h in cells)
        out += f'<path class="i"{after(delay)} fill="{colour}" d="{d}"/>'
    return out


def svg(w, h, label, body, css="", top=False, corner=""):
    r = 12
    tl = tr = r if top else 0
    bl, br = r if corner == "left" else 0, r if corner == "right" else 0
    shape = (f"M0 {tl}a{tl} {tl} 0 0 1 {tl} {-tl}H{w - tr}a{tr} {tr} 0 0 1 {tr} {tr}"
             f"V{h - br}a{br} {br} 0 0 1 {-br} {br}H{bl}a{bl} {bl} 0 0 1 {-bl} {-bl}z")
    face = f"@font-face{{font-family:M;src:url(data:font/woff2;base64,{ART['mono']}) format('woff2')}}" if "<text" in body else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">'
            f"<title>{escape(label)}</title><style>{face}{CSS}{css}</style>"
            f'<clipPath id="c"><path d="{shape}"/></clipPath><path d="{shape}" fill="{BG}"/>'
            f'<g clip-path="url(#c)">{body}</g></svg>')


def hero():
    rows, rnd, groups = ART["figure"], random.Random(3), {}
    n, c, top = len(rows[0]), 4.6, 34
    h, axis = round(top + len(rows) * c), 57
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            t = int(ch)
            if not t:
                continue
            if t < 6:
                # the cloak comes apart at both sides
                if rnd.random() > (min(x, n - 1 - x) + 2) / 12 + max(0, 60 - y) / 30:
                    continue
                delay = round((1 - y / len(rows)) * 1.1 + rnd.random() * .8, 1)
            else:
                delay = round(1.9 + (x - 40) * .025, 1)
            groups.setdefault((delay, FIGURE[t]), []).append((W / 2 + (x - axis) * c, top + y * c, c, c))
    return svg(W, h, CFG["name"], squares(groups, .7), top=True)


def bat(cx, cy):
    c, groups, eyes = 4.4, {}, ""
    for x, y, w, h, t in ART["bat"]:
        px, py = cx + (x - 39.5) * c, cy + (y - 16) * c
        if t == 9 and y > 4:
            eyes += f"M{px:.2f} {py:.2f}h{c*w-.7:.2f}v{c*h-.7:.2f}h-{c*w-.7:.2f}z"
            continue
        far = abs(x + w / 2 - 39.5)
        groups.setdefault((round(.2 + far * .035, 1), BAT[5 if t == 9 else t]), []).append((px, py, w * c, h * c))
    return squares(groups, .7) + f'<g class="i"{after(1.9)}><path class="e" fill="#ff2d20" d="{eyes}"/></g>'


def mask(cx, cy):
    rows, c, groups = ART["mask"], 2.5, {}
    mid_x, mid_y = len(rows[0]) / 2, len(rows) / 2
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            if ch == "r":     # the red edge closes from the top down, both sides together
                delay = 1.1 + y * .011
            else:
                delay = (.2 if ch == "d" else .6) + math.hypot(x + .5 - mid_x, y - mid_y) * .012
            groups.setdefault((round(delay, 1), MASK[ch]), []).append((cx + (x - mid_x) * c, cy + (y - mid_y) * c, c, c))
    return squares(groups, .35)


def site(s, right):
    w, h = W // 2, 392
    body = rule(0 if right else PAD, w - PAD if right else w)
    if right:
        body += f'<path d="M.5 0V{h}" stroke="{LINE}"/>'
    body += {"bat": bat, "mask": mask}[s["art"]](w / 2, 152)
    body += serif(PAD, 322, s["name"], 40, cls="u", delay=.5)
    body += serif(PAD, 352, s["line"], 19, DIM, italic=True, cls="u", delay=.6)
    soon = s["note"] != "visit"
    body += mono(w - PAD - (0 if soon else 14), 320, s["note"], 13.5, RED if soon else DIM, "end")
    if not soon:
        body += arrow(w - PAD - 8, 320)
    css = ".e{animation:e 3.6s 2.6s ease-in-out infinite}@keyframes e{50%{opacity:.35}}" if s["art"] == "bat" else ""
    return svg(w, h, f'{s["name"]}. {s["line"]}', body, css)


def project():
    p, h = CFG["project"], 232
    body = rule(PAD, W - PAD) + serif(PAD, 82, p["name"], 52, cls="u", delay=.1)
    for i, line in enumerate(p["lines"]):
        body += serif(PAD, 120 + i * 26, line, 21, DIM, italic=True, cls="u", delay=.25 + i * .1)
    body += mono(PAD, 188, "view the source", 14, INK) + arrow(PAD + 130, 188, INK)
    for i, (k, v) in enumerate(p["facts"]):
        x, y = 440 + (i % 2) * 190, 44 + (i // 2) * 78
        body += rule(x, x + 170, y + .5) + mono(x, y + 24, k, 13) + serif(x, y + 50, v, 20, cls="u", delay=.3 + i * .1)
    return svg(W, h, f'{p["name"]}. ' + " ".join(p["lines"]), body)


def year(cal):
    weeks = cal["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    best = max(days, key=lambda d: d["contributionCount"])
    active = sum(d["contributionCount"] > 0 for d in days)
    when = date.fromisoformat(best["date"])
    h, p, y0 = 262, (W - 2 * PAD + 2.4) / len(weeks), 112
    body = rule(PAD, W - PAD)
    figures = [(f'{cal["totalContributions"]:,}', "contributions in a year"), (str(active), "active days"),
               (str(best["contributionCount"]), f"on the busiest, {when:%b} {when.day}")]
    x = PAD
    for i, (a, b) in enumerate(figures):
        body += serif(x, 74, a, 46, RED if i == 2 else INK, cls="u", delay=.1 + i * .12)
        wide = sum(ART["serif"][c][0] for c in a) * .046
        body += mono(x + wide + 10, 74, b, 13.5)
        x += wide + 10 + len(b) * 7.91 + 30
    groups, last = {}, -9
    for i, w in enumerate(weeks):
        first = date.fromisoformat(w["contributionDays"][0]["date"])
        if first.day <= 7 and i - last > 2 and i < len(weeks) - 1:
            body += mono(PAD + i * p, y0 + 7 * p + 18, f"{first:%b}", 12.5)
            last = i
        for d in w["contributionDays"]:
            r = (date.fromisoformat(d["date"]).weekday() + 1) % 7
            col = RED if d is best else YEAR[d["contributionLevel"]]
            delay = 0 if col == YEAR["NONE"] else round(.3 + i * .025, 1)
            groups.setdefault((delay, col), []).append((PAD + i * p, y0 + r * p, p, p))
    return svg(W, h, f'{cal["totalContributions"]} contributions in the last 12 months', body + squares(groups, 2.4))


def about():
    rows, step, top = CFG["about"], 46, 92
    h = top + step * (len(rows) - 1) + 46
    body = rule(PAD, W - PAD) + mono(PAD, 46, "about", 13)
    for i, (sha, day, line) in enumerate(rows):
        y, delay = top + i * step, .1 + i * .16
        if i < len(rows) - 1:
            body += f'<path class="i"{after(delay + .15)} d="M{PAD + 5.5} {y + 4}v{step - 17}" stroke="#55524b"/>'
        look = f'fill="{RED}"' if i == 0 else 'fill="#97938a"'
        body += f'<path class="i"{after(delay)} {look} d="M{PAD} {y - 11}h11v11h-11z"/>'
        body += mono(PAD + 32, y, sha, 13.5) + serif(PAD + 112, y + 1, line, 23, cls="u", delay=delay)
        d = date.fromisoformat(day)
        body += mono(W - PAD, y, f"{d:%b %Y}", 13.5, anchor="end")
    return svg(W, h, "; ".join(r[2] for r in rows), body)


def stack():
    items, per, c, rh = CFG["stack"], 6, 2.75, 104
    h = 92 + rh * math.ceil(len(items) / per) - 8
    body = rule(PAD, W - PAD) + mono(PAD, 46, "stack", 13)
    step = (W - 2 * PAD - 16 * c - 40) / (per - 1)
    for i, (key, label) in enumerate(items):
        x0, y0 = PAD + 20 + (i % per) * step, 82 + (i // per) * rh
        groups = {}
        for x, y, t in ART["icons"][key]:
            delay = round(.1 + i * .07 + (15 - y) * .015, 1)
            groups.setdefault((delay, INK if t == 1 else DIM), []).append((x0 + x * c, y0 + y * c, c, c))
        body += squares(groups, .45) + mono(x0 + 8 * c, y0 + 16 * c + 24, label, 13.5, anchor="middle")
    return svg(W, h, "Stack: " + ", ".join(label for _, label in items), body)


GLYPH = {
    "globe": ["..#####..", ".#..#..#.", "#...#...#", "#########", "#...#...#", "#########", "#...#...#", ".#..#..#.", "..#####.."],
    "download": ["....#....", "....#....", "....#....", "....#....", ".#..#..#.", "..#.#.#..", "...###...", "#...#...#", "#########"],
}


def button(item, right):
    key, label, _ = item
    w, h, bw, bh = W // 2, 136, W // 2 - PAD - 10, 60
    x, y = (10, 38) if right else (PAD, 38)
    ink = BG if right else INK
    body = rule(0 if right else PAD, w - PAD if right else w)
    body += (f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" fill="{INK}"/>' if right else
             f'<rect x="{x + .5}" y="{y + .5}" width="{bw - 1}" height="{bh - 1}" fill="none" stroke="#55524b"/>')
    size = 27
    wide = sum(170 if ch == " " else ART["serif"][ch][0] for ch in label) * size / 1000
    start = x + (bw - wide - 36) / 2
    d = "".join(f"M{start + a * 2.4:.1f} {y + 19.5 + b * 2.4:.1f}h2v2h-2z"
                for b, row in enumerate(GLYPH[key]) for a, ch in enumerate(row) if ch == "#")
    body += f'<path fill="{ink}" d="{d}"/>' + serif(start + 36, y + 39, label, size, ink)
    return svg(w, h, label, body, corner="right" if right else "left")


def main():
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.svg"):
        old.unlink()
    cal, sites, p, links = calendar(), CFG["sites"], CFG["project"], CFG["links"]
    sheet = [
        ("hero", hero(), CFG["name"], sites[0]["url"]),
        *((f"site-{i+1}", site(s, i == 1), f'{s["name"]}. {s["line"]}', s["url"]) for i, s in enumerate(sites)),
        ("about", about(), "; ".join(r[2] for r in CFG["about"]), None),
        ("project", project(), f'{p["name"]}. {" ".join(p["lines"])}', p["url"]),
        ("stack", stack(), "Stack: " + ", ".join(label for _, label in CFG["stack"]), None),
        ("year", year(cal), "Contributions over the last year", f'https://github.com/{CFG["login"]}?tab=repositories'),
        *((f"link-{i+1}", button(l, i == 1), l[1], l[2]) for i, l in enumerate(links)),
    ]
    html = ""
    for name, data, alt, url in sheet:
        (OUT / f"{name}.svg").write_text(data, encoding="utf-8", newline="\n")
        width = "50%" if name.startswith(("site", "link")) else "100%"
        tag = f'<img src="cards/{name}.svg" width="{width}" align="top" alt="{escape(alt)}">'
        html += f'<a href="{url}">{tag}</a>' if url else tag
    # one line, no spaces: the cards have to touch to read as a single sheet
    (ROOT / "README.md").write_text(f"<p>{html}</p>\n", encoding="utf-8", newline="\n")
    print({name: f"{len(data) // 1024} KB" for name, data, _, _ in sheet})


if __name__ == "__main__":
    main()
