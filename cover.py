#!/usr/bin/env python3
"""Draw a simple typographic cover (2:1 SVG) for a project that has no image.

    python3 cover.py "Project title" "Kicker · tags" covers/my-repo.svg [--accent "#E8620C"]

Bone background, ink title, one accent rule, in the site's style. Standard library only.
Covers are shown as <img>, so they can't follow dark mode; they're kept light on purpose.
"""
import html
import sys
import textwrap


def main():
    args = [a for a in sys.argv[1:]]
    accent = "#E8620C"
    if "--accent" in args:
        i = args.index("--accent")
        accent = args[i + 1]
        del args[i:i + 2]
    if len(args) != 3:
        sys.exit(__doc__)
    title, kicker, out = args
    lines = textwrap.wrap(title, 22)[:3]
    size = 76 if len(lines) == 1 else 64 if len(lines) == 2 else 54
    y0 = 300 - (len(lines) - 1) * size * 0.55
    text = "".join(
        f'<text x="72" y="{y0 + i * size * 1.08:.0f}" font-size="{size}">{html.escape(l)}</text>' for i, l in enumerate(lines))
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 600" width="1200" height="600">
<rect width="1200" height="600" fill="#F4EEE3"/>
<rect x="72" y="72" width="96" height="8" fill="{html.escape(accent)}"/>
<text x="72" y="140" font-family="IBM Plex Mono, ui-monospace, Menlo, monospace" font-size="24" letter-spacing="2" fill="#6B6054">{html.escape(kicker.upper())}</text>
<g font-family="Bricolage Grotesque, system-ui, -apple-system, Segoe UI, sans-serif" font-weight="800" letter-spacing="-2" fill="#1C1712">{text}</g>
<line x1="72" y1="528" x2="1128" y2="528" stroke="#1C1712" stroke-width="3"/>
</svg>
"""
    open(out, "w", encoding="utf-8").write(svg)
    print("wrote", out)


if __name__ == "__main__":
    main()
