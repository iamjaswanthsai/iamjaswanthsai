#!/usr/bin/env python3
"""Render 9 animated SVG profile cards (dark + light) into profile/cards/.

Pure Python + Pillow. SMIL animation only — no JavaScript, no external refs.
Every card is 980 wide, loops ~8s: build (staggered) -> hold -> clear.
"""
import html
import json
import math
from pathlib import Path

from PIL import Image, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "profile" / "config.json").read_text())
DATA_PATH = ROOT / "profile" / "data" / "github.json"
DATA = json.loads(DATA_PATH.read_text()) if DATA_PATH.exists() else {}
OUT = ROOT / "profile" / "cards"
W = 980
FONT = "ui-monospace,Menlo,Consolas,monospace"
DUR = "8s"

THEMES = {
    "dark": {"bg": "#0d1117", "card": "#161b22", "text": "#e6edf3",
             "muted": "#8b949e", "accent": "#39d353",
             "ramp": ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]},
    "light": {"bg": "#ffffff", "card": "#f6f8fa", "text": "#1f2328",
              "muted": "#57606a", "accent": "#1a7f37",
              "ramp": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"]},
}

GLYPHS = {
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "N": ["#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    " ": ["....."] * 7,
}


def esc(s):
    return html.escape(str(s), quote=True)


def fade(delay, hold_until=0.88):
    """Build-hold-clear opacity loop starting after `delay` seconds."""
    return (f'<animate attributeName="opacity" values="0;1;1;0" '
            f'keyTimes="0;0.06;{hold_until};1" dur="{DUR}" '
            f'begin="{delay:.2f}s" repeatCount="indefinite"/>')


def card(theme, height, body, title):
    t = THEMES[theme]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
            f'viewBox="0 0 {W} {height}" role="img" aria-label="{esc(title)}">'
            f'<rect width="{W}" height="{height}" rx="14" fill="{t["bg"]}"/>'
            f'{body}</svg>')


def header_label(t, label, cmd, x=36, y=42):
    return (f'<rect x="{x}" y="{y-12}" width="12" height="12" rx="3" fill="{t["accent"]}"/>'
            f'<text x="{x+22}" y="{y}" font-family="{FONT}" font-size="18" '
            f'font-weight="bold" fill="{t["text"]}">{esc(label)}</text>'
            f'<text x="{x+22+len(label)*11+14}" y="{y}" font-family="{FONT}" '
            f'font-size="14" fill="{t["muted"]}">{esc(cmd)}</text>')


def pixel_face(theme):
    """Avatar redrawn as a 40x40 grid of rounded squares.
    Brightness -> 5-step green ramp; darker pixels get stronger squares,
    near-white background is left empty so the face silhouette reads."""
    t = THEMES[theme]
    img = Image.open(ROOT / CONFIG["avatar"]).convert("L")
    # Tighten on the face: crop centre square slightly in from the edges.
    w, h = img.size
    side = int(min(w, h) * 0.94)
    img = img.crop(((w - side) // 2, int(h * 0.02),
                    (w - side) // 2 + side, int(h * 0.02) + side))
    img = ImageEnhance.Contrast(img).enhance(1.15)
    cols = rows = 40
    small = img.resize((cols, rows))
    px = list(small.getdata())
    cell, gap = 6.4, 1.5
    x0, y0 = 640, 28
    out, idx = [], 0
    for r in range(rows):
        for c in range(cols):
            v = px[r * cols + c]
            if v > 240:  # plain background
                continue
            # Skin (~150-200) lands mid-ramp, hair/beard/eyes strongest.
            level = 4 if v < 70 else 3 if v < 120 else 2 if v < 175 else 1
            x, y = x0 + c * (cell + gap), y0 + r * (cell + gap)
            delay = (r * cols + c) * 0.0016
            out.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" '
                f'rx="1.6" fill="{t["ramp"][level]}" opacity="0">'
                f'{fade(delay)}</rect>')
            idx += 1
    return "".join(out)


def pixel_name(t, text, x0, y0, cell=13, gap=3.5):
    out, idx = [], 0
    for li, ch in enumerate(text):
        for r, row in enumerate(GLYPHS.get(ch, GLYPHS[" "])):
            for c, p in enumerate(row):
                x = x0 + (li * 6 + c) * (cell + gap)
                y = y0 + r * (cell + gap)
                if p == "#":
                    out.append(
                        f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" '
                        f'rx="3" fill="{t["accent"]}" opacity="0">'
                        f'{fade(idx * 0.022)}</rect>')
                    idx += 1
                else:
                    out.append(
                        f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" '
                        f'rx="3" fill="{t["accent"]}" opacity="0.07"/>')
    return "".join(out)


def c1_header(theme):
    t = THEMES[theme]
    body = [pixel_face(theme), pixel_name(t, CONFIG["display_name"], 40, 52, cell=11.5, gap=3)]
    body.append(f'<text x="40" y="212" font-family="{FONT}" font-size="21" '
                f'font-weight="bold" fill="{t["accent"]}" opacity="0">'
                f'{esc(CONFIG["tagline"])}{fade(0.9)}</text>')
    body.append(f'<text x="40" y="248" font-family="{FONT}" font-size="16" '
                f'fill="{t["muted"]}" opacity="0">'
                f'{esc(CONFIG["location"])} · {esc(CONFIG["company"])} · '
                f'{esc(CONFIG["education"])}{fade(1.1)}</text>')
    metrics = " · ".join(f'{m["value"]} {m["label"]}' for m in CONFIG["metrics"][:4])
    body.append(f'<text x="40" y="280" font-family="{FONT}" font-size="15" '
                f'fill="{t["text"]}" opacity="0">{esc(metrics)}{fade(1.3)}</text>')
    body.append(f'<text x="40" y="308" font-family="{FONT}" font-size="13" '
                f'fill="{t["muted"]}" opacity="0">$ open to Applied AI / LLM '
                f'Engineer roles{fade(1.5)}</text>')
    return card(theme, 340, "".join(body), f'{CONFIG["name"]} — {CONFIG["tagline"]}')


def c2_about(theme):
    t = THEMES[theme]
    items = CONFIG["about"]
    height = 84 + len(items) * 46
    body = [header_label(t, "about", "git log --graph")]
    for i, it in enumerate(items):
        y = 100 + i * 46
        delay = 0.25 + i * 0.35
        parts = [f'<circle cx="56" cy="{y-5}" r="6" fill="{t["bg"]}" '
                 f'stroke="{t["accent"]}" stroke-width="2.5"/>']
        if i < len(items) - 1:
            parts.append(f'<line x1="56" y1="{y+3}" x2="56" y2="{y+39}" '
                         f'stroke="{t["accent"]}" stroke-width="2" opacity="0.45"/>')
        parts.append(f'<text x="82" y="{y}" font-family="{FONT}" font-size="15" '
                     f'fill="{t["muted"]}">{esc(it["hash"])}</text>')
        x = 172
        if it["ref"]:
            parts.append(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="15" '
                         f'font-weight="bold" fill="{t["accent"]}">{esc(it["ref"])}</text>')
            x += 152
        parts.append(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="15" '
                     f'fill="{t["text"]}">{esc(it["message"])}</text>')
        parts.append(f'<text x="{W-36}" y="{y}" text-anchor="end" font-family="{FONT}" '
                     f'font-size="13" fill="{t["muted"]}">{esc(it["when"])}</text>')
        body.append(f'<g opacity="0">{"".join(parts)}{fade(delay)}</g>')
    return card(theme, height, "".join(body), "About — git log")


def c3_stack(theme):
    t = THEMES[theme]
    tech = CONFIG["stack"]
    cols, cw, ch, gap = 6, 142, 94, 12
    rows = math.ceil(len(tech) / cols)
    height = 72 + rows * (ch + gap) + 18
    body = [header_label(t, "stack", f'ls ~/stack | wc -l  {len(tech)}')]
    for i, item in enumerate(tech):
        x = 36 + (i % cols) * (cw + gap)
        y = 66 + (i // cols) * (ch + gap)
        body.append(
            f'<g opacity="0"><rect x="{x}" y="{y}" width="{cw}" height="{ch}" '
            f'rx="10" fill="{t["card"]}"/>'
            f'<rect x="{x+16}" y="{y+14}" width="36" height="36" rx="8" '
            f'fill="{item["color"]}"/>'
            f'<text x="{x+34}" y="{y+38}" text-anchor="middle" font-family="{FONT}" '
            f'font-size="15" font-weight="bold" fill="#ffffff">{esc(item["abbr"])}</text>'
            f'<text x="{x+16}" y="{y+74}" font-family="{FONT}" font-size="14" '
            f'fill="{t["text"]}">{esc(item["name"])}</text>'
            f'{fade(0.2 + i * 0.16)}</g>')
    return card(theme, height, "".join(body), "Tech stack")


def c4_stats(theme):
    t = THEMES[theme]
    stats = DATA.get("stats", {})
    rows = [("commits", stats.get("commits")), ("pull requests", stats.get("prs")),
            ("issues", stats.get("issues")), ("stars", stats.get("stars")),
            ("followers", stats.get("followers")), ("public repos", stats.get("repos"))]
    rows = [(k, v if v is not None else 0) for k, v in rows]
    height = 330
    base, top = 268, 84
    body = [header_label(t, "stats", f'gh api users/{CONFIG["username"]}')]
    slot = (W - 120) / len(rows)
    peak = max([v for _, v in rows] + [1])
    for i, (label, value) in enumerate(rows):
        cx = 60 + slot * i + slot / 2
        # Log-ish scale so small counts still show a tower.
        frac = math.log1p(value) / math.log1p(peak) if peak > 1 else value / peak
        h = 14 + frac * (base - top - 30)
        blocks = max(1, round(h / 22))
        for b in range(blocks):
            y = base - (b + 1) * 22 + 4
            level = min(4, 1 + b)
            body.append(
                f'<rect x="{cx-30:.0f}" y="{y}" width="60" height="18" rx="4" '
                f'fill="{t["ramp"][level]}" opacity="0">'
                f'{fade(0.3 + i * 0.18 + b * 0.12)}</rect>')
        body.append(f'<text x="{cx:.0f}" y="{base - blocks*22 - 8}" text-anchor="middle" '
                    f'font-family="{FONT}" font-size="19" font-weight="bold" '
                    f'fill="{t["text"]}" opacity="0">{value}{fade(0.6 + i * 0.18)}</text>')
        body.append(f'<text x="{cx:.0f}" y="{base + 26}" text-anchor="middle" '
                    f'font-family="{FONT}" font-size="13" fill="{t["muted"]}">'
                    f'{esc(label)}</text>')
    body.append(f'<line x1="48" y1="{base+4}" x2="{W-48}" y2="{base+4}" '
                f'stroke="{t["muted"]}" stroke-width="1.5" opacity="0.5"/>')
    return card(theme, height, "".join(body), "GitHub stats")


LANG_COLORS = {"Python": "#3776AB", "JavaScript": "#F1E05A", "Java": "#B07219",
               "HTML": "#E34C26", "CSS": "#563D7C", "Jupyter Notebook": "#DA5B0B",
               "TypeScript": "#3178C6", "Shell": "#89E051"}


def c5_languages(theme):
    t = THEMES[theme]
    langs = DATA.get("languages") or {"Python": 1}
    total = sum(langs.values()) or 1
    ranked = sorted(langs.items(), key=lambda kv: -kv[1])
    # Largest-remainder allocation of exactly 100 squares.
    raw = [(name, n / total * 100) for name, n in ranked]
    squares = {name: int(v) for name, v in raw}
    for name, _ in sorted(raw, key=lambda kv: -(kv[1] - int(kv[1])))[:100 - sum(squares.values())]:
        squares[name] += 1
    order = []
    for name, _ in ranked:
        order += [name] * squares[name]
    height = 340
    body = [header_label(t, "languages", "100 squares = 100% of code")]
    cell, gap, cols = 34, 8, 20
    x0 = (W - cols * (cell + gap) + gap) / 2
    for i, name in enumerate(order[:100]):
        x = x0 + (i % cols) * (cell + gap)
        y = 72 + (i // cols) * (cell + gap)
        body.append(f'<rect x="{x:.0f}" y="{y}" width="{cell}" height="{cell}" rx="6" '
                    f'fill="{LANG_COLORS.get(name, t["accent"])}" opacity="0">'
                    f'{fade(i * 0.018)}</rect>')
    lx = 60
    for name, nbytes in ranked:
        pct = nbytes / total * 100
        if pct < 1:
            continue
        label = f"{name} {pct:.1f}%"
        body.append(f'<rect x="{lx}" y="302" width="14" height="14" rx="3" '
                    f'fill="{LANG_COLORS.get(name, t["accent"])}"/>'
                    f'<text x="{lx+20}" y="314" font-family="{FONT}" font-size="14" '
                    f'fill="{t["text"]}">{esc(label)}</text>')
        lx += 34 + len(label) * 8.6
    return card(theme, height, "".join(body), "Languages by share of code")


def c6_streak(theme):
    t = THEMES[theme]
    cal = DATA.get("calendar", {})
    days = cal.get("days", [])[-371:]
    # Pad to full weeks of 7 (columns = weeks, rows = weekdays).
    while len(days) % 7:
        days = [{"date": "", "count": 0, "level": 0}] + days
    weeks = len(days) // 7
    cell, gap = 13.5, 3.2
    grid_w = weeks * (cell + gap)
    x0 = (W - grid_w) / 2
    height = 300
    body = [header_label(t, "streak", "contributions, last year")]
    for i, d in enumerate(days):
        col, row = divmod(i, 7)
        x, y = x0 + col * (cell + gap), 84 + row * (cell + gap)
        level = max(0, min(4, d.get("level", 0)))
        body.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell}" height="{cell}" '
                    f'rx="3" fill="{t["ramp"][level]}" opacity="0">'
                    f'{fade(col * 0.035)}</rect>')
    total = cal.get("total", sum(d.get("count", 0) for d in days))
    note = " (sample until token is available)" if DATA.get("calendar_is_sample") else ""
    body.append(f'<text x="{W/2}" y="248" text-anchor="middle" font-family="{FONT}" '
                f'font-size="16" fill="{t["text"]}" opacity="0">'
                f'{total} contributions in the last year{esc(note)}{fade(1.6)}</text>')
    lx = W / 2 - 120
    body.append(f'<text x="{lx-8}" y="280" text-anchor="end" font-family="{FONT}" '
                f'font-size="12" fill="{t["muted"]}">less</text>')
    for lvl in range(5):
        body.append(f'<rect x="{lx + lvl*22}" y="268" width="15" height="15" rx="3" '
                    f'fill="{t["ramp"][lvl]}"/>')
    body.append(f'<text x="{lx + 5*22 + 6}" y="280" font-family="{FONT}" '
                f'font-size="12" fill="{t["muted"]}">more</text>')
    return card(theme, height, "".join(body), "Contribution streak")


def c7_projects(theme):
    t = THEMES[theme]
    projects = CONFIG["projects"]
    height = 76 + len(projects) * 72 + 14
    body = [header_label(t, "projects", "ls ~/projects")]
    for i, p in enumerate(projects):
        y = 66 + i * 72
        body.append(
            f'<g opacity="0"><rect x="36" y="{y}" width="{W-72}" height="60" rx="10" '
            f'fill="{t["card"]}"/>'
            f'<rect x="54" y="{y+16}" width="12" height="12" rx="3" fill="{t["accent"]}"/>'
            f'<text x="78" y="{y+27}" font-family="{FONT}" font-size="17" '
            f'font-weight="bold" fill="{t["accent"]}">{esc(p["name"])}</text>'
            f'<text x="78" y="{y+49}" font-family="{FONT}" font-size="14" '
            f'fill="{t["muted"]}">{esc(p["description"])}</text>'
            f'<text x="{W-54}" y="{y+27}" text-anchor="end" font-family="{FONT}" '
            f'font-size="13" fill="{t["muted"]}">github.com/{CONFIG["username"]}/'
            f'{esc(p["name"])}</text>{fade(0.25 + i * 0.35)}</g>')
    return card(theme, height, "".join(body), "Projects")


def c8_links(theme):
    t = THEMES[theme]
    links = [("GitHub", f'github.com/{CONFIG["username"]}'),
             ("LinkedIn", "linkedin.com/in/jaswanthsai"),
             ("Email", CONFIG["links"]["email"])]
    height = 250
    body = [header_label(t, "links", "cat ~/.socials")]
    cw = (W - 72 - 2 * 14) / 3
    for i, (name, handle) in enumerate(links):
        x = 36 + i * (cw + 14)
        body.append(
            f'<g opacity="0"><rect x="{x:.0f}" y="78" width="{cw:.0f}" height="118" '
            f'rx="12" fill="{t["card"]}"/>'
            f'<circle cx="{x+cw/2:.0f}" cy="118" r="17" fill="{t["accent"]}"/>'
            f'<text x="{x+cw/2:.0f}" y="125" text-anchor="middle" font-family="{FONT}" '
            f'font-size="16" font-weight="bold" fill="{t["bg"]}">{esc(name[0])}</text>'
            f'<text x="{x+cw/2:.0f}" y="162" text-anchor="middle" font-family="{FONT}" '
            f'font-size="16" font-weight="bold" fill="{t["text"]}">{esc(name)}</text>'
            f'<text x="{x+cw/2:.0f}" y="184" text-anchor="middle" font-family="{FONT}" '
            f'font-size="12.5" fill="{t["muted"]}">{esc(handle)}</text>'
            f'{fade(0.3 + i * 0.35)}</g>')
    return card(theme, height, "".join(body), "Links")


def c9_footer(theme):
    t = THEMES[theme]
    lines = [f'$ git push origin main',
             f'  {CONFIG["username"]}/{CONFIG["username"]}  main -> main',
             f'$ thanks for stopping by — let\'s build something measured.']
    height = 210
    body = []
    for i, line in enumerate(lines):
        y = 72 + i * 44
        color = t["accent"] if line.startswith("$") else t["muted"]
        body.append(f'<text x="48" y="{y}" font-family="{FONT}" font-size="18" '
                    f'fill="{color}" opacity="0">{esc(line)}{fade(0.4 + i * 0.7)}</text>')
    # Blinking cursor after the last line.
    cx = 48 + len(lines[-1]) * 10.8 + 8
    body.append(f'<rect x="{cx:.0f}" y="142" width="11" height="20" fill="{t["accent"]}">'
                f'<animate attributeName="opacity" values="1;0;1" dur="1.1s" '
                f'repeatCount="indefinite"/></rect>')
    return card(theme, height, "".join(body), "Footer — git push")


CARDS = [("1-header", c1_header), ("2-about", c2_about), ("3-stack", c3_stack),
         ("4-stats", c4_stats), ("5-languages", c5_languages),
         ("6-streak", c6_streak), ("7-projects", c7_projects),
         ("8-links", c8_links), ("9-footer", c9_footer)]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in CARDS:
        for theme in ("dark", "light"):
            path = OUT / f"{name}-{theme}.svg"
            path.write_text(fn(theme))
            print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
