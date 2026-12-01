#!/usr/bin/env python3
"""Build index.html from projects.json. Python standard library only, no installs.

    python3 build.py            # read projects.json next to this file, write index.html
    python3 build.py --check    # only validate projects.json and the files it points to

One page, one sticky top bar. It opens with a short About (name, photo, intro,
quick facts, what you're open to) and goes straight into the work: each entry in
"sections" is a numbered index of projects (mark one "featured": true to lead
with it), then a short expandable Experience list (the resume has the rest),
More about me and Contact (email first). Every section is a plain anchor
(/#research, /#experience, /#about, /#contact) and works without JavaScript.

Design: bone/cream page, ink type, ONE accent color (set "accent" in
projects.json; the darker/lighter text shades and dark mode are derived from it),
hairline rules instead of cards, Bricolage Grotesque + IBM Plex Mono.
"""
import colorsys
import datetime
import hashlib
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- colors
# Light and dark tokens live in ONE place so they never drift apart.
BASE = {
    "light": {"bg": "#F4EEE3", "paper": "#FBF7F0", "ink": "#1C1712", "muted": "#6B6054", "line": "#DDD2C0", "rule": "#1C1712"},
    "dark": {"bg": "#15110D", "paper": "#1D1813", "ink": "#F1E9DC", "muted": "#B3A795", "line": "#342A20", "rule": "#F1E9DC"},
}
DEFAULT_ACCENT = "#E8620C"  # orange


def _rgb(h):
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        raise ValueError(f"not a hex color: #{h}")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(c))):02X}" for c in rgb)


def _mix(a, b, t):
    """t=0 gives a, t=1 gives b."""
    ra, rb = _rgb(a), _rgb(b)
    return _hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))


def _lum(h):
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _readable(color, bg, toward, start):
    """Push color toward black/white until it reads as text on bg (WCAG AA, 4.5:1)."""
    t = start
    c = _mix(color, toward, t)
    while contrast(c, bg) < 4.5 and t < 1:
        t = min(1, t + 0.05)
        c = _mix(color, toward, t)
    return c


def _dark_variant(h):
    """Lighter, still saturated version of the accent for dark mode (#E8620C -> about #FF8A3D)."""
    hh, l, s = colorsys.rgb_to_hls(*(c / 255 for c in _rgb(h)))
    return _hex(tuple(c * 255 for c in colorsys.hls_to_rgb(hh, min(l + 0.13, 0.78), min(1.0, s * 1.15))))


def accent_tokens(spec):
    """"accent": "#1F6FEB"  or  {"light": "#1F6FEB", "dark": "#58A6FF"}"""
    if isinstance(spec, dict):
        light = spec.get("light") or DEFAULT_ACCENT
        dark = spec.get("dark") or _dark_variant(light)
    else:
        light = spec or DEFAULT_ACCENT
        dark = _dark_variant(light)
    _rgb(light), _rgb(dark)  # validate early
    out = {}
    for mode, acc, toward, start in (("light", light, "#000000", 0.25), ("dark", dark, "#FFFFFF", 0.2)):
        bg, ink_dark = BASE[mode]["bg"], BASE["light"]["ink"]
        on = ink_dark if contrast(acc, ink_dark) >= contrast(acc, "#FFFFFF") else "#FFFFFF"
        out[mode] = {"accent": acc, "accent-ink": _readable(acc, bg, toward, start), "on-accent": on}
    return out


def tokens_css(accent):
    acc = accent_tokens(accent)

    def block(mode):
        t = {**BASE[mode], **acc[mode]}
        return "".join(f"--{k}:{v};" for k, v in t.items()) + f"color-scheme:{mode}"

    return (f":root{{{block('light')};--display:\"Bricolage Grotesque\",system-ui,-apple-system,\"Segoe UI\",sans-serif;"
            f"--mono:\"IBM Plex Mono\",ui-monospace,\"SF Mono\",Menlo,monospace}}\n"
            f"@media (prefers-color-scheme:dark){{:root:not([data-theme=\"light\"]){{{block('dark')}}}}}\n"
            f":root[data-theme=\"dark\"]{{{block('dark')}}}\n")


CSS = """
/* Bone page, ink type, one accent. Hairline rules instead of cards.
   Bricolage Grotesque for reading, IBM Plex Mono for numbers, dates and labels. */
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:64px}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}*{transition:none!important}}
body{margin:0;background:var(--bg);color:var(--ink);font:400 17px/1.6 var(--display);font-optical-sizing:auto;-webkit-font-smoothing:antialiased}
a{color:inherit}
h1,h2,h3{text-wrap:balance}
p{text-wrap:pretty}
.mono{font:500 .74rem/1.4 var(--mono);text-transform:uppercase;letter-spacing:.07em;color:var(--muted)}
:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
.skip{position:absolute;left:-999px;top:8px;background:var(--ink);color:var(--bg);padding:8px 12px;z-index:30}
.skip:focus{left:8px}
.wrap{max-width:1120px;margin:0 auto;padding:0 max(20px,env(safe-area-inset-left,0px))}

/* the one bar */
.bar{position:sticky;top:0;z-index:20;background:var(--bg);border-bottom:1.5px solid var(--rule)}
.bar .wrap{display:flex;align-items:center;gap:28px;height:58px}
.brand{font:800 1.05rem/1 var(--display);letter-spacing:-.02em;text-decoration:none;white-space:nowrap}
.nav{display:flex;gap:22px;margin-left:auto}
.nav a{position:relative;text-decoration:none;font-weight:600;font-size:.95rem;color:var(--muted);white-space:nowrap;padding:4px 0;transition:color .15s}
.nav a .n{font:500 .68rem var(--mono);margin-left:4px;vertical-align:.12em}
.nav a::after{content:"";position:absolute;left:0;right:0;bottom:-2px;height:2px;background:var(--accent);transform:scaleX(0);transform-origin:left;transition:transform .2s}
.nav a:hover,.nav a[aria-current=true]{color:var(--ink)}
.nav a[aria-current=true]::after{transform:scaleX(1)}
.bar-acts{display:flex;gap:8px}
.btn{display:inline-flex;align-items:center;gap:6px;padding:8px 14px;border:1.5px solid var(--ink);border-radius:3px;background:none;color:var(--ink);font:600 .9rem/1.2 var(--display);text-decoration:none;cursor:pointer;transition:background .15s,color .15s;white-space:nowrap}
.btn:hover{background:var(--ink);color:var(--bg)}
.btn.solid{background:var(--accent);border-color:var(--accent);color:var(--on-accent)}
.btn.solid:hover{background:var(--ink);border-color:var(--ink);color:var(--bg)}
.bar .btn{padding:6px 12px;font-size:.85rem}

/* opening: a short About */
.hero{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:64px;align-items:center;padding:56px 0 60px;border-bottom:1.5px solid var(--rule)}
.hero.nophoto{grid-template-columns:minmax(0,1fr)}
.hero h1{font:800 clamp(2.5rem,5.2vw,4.1rem)/1 var(--display);letter-spacing:-.04em;margin:0 0 22px}
.hero h1 .nick{color:var(--accent-ink)}
.hero .intro{font-size:1.16rem;line-height:1.55;max-width:54ch;margin:0 0 26px}
.facts{display:flex;flex-wrap:wrap;gap:14px 30px;margin:0 0 24px;padding:16px 0 0;border-top:1px solid var(--line)}
.facts dt{margin:0}
.facts dd{margin:2px 0 0;font-weight:700}
.avail{margin:0 0 24px;font-size:.98rem;color:var(--muted);border-left:2px solid var(--accent);padding-left:12px;max-width:54ch}
.acts{display:flex;flex-wrap:wrap;gap:10px}
.photo{margin:0}
.photo img{display:block;width:100%;aspect-ratio:4/5;object-fit:cover;object-position:var(--focus,50% 30%);border-radius:3px;background:var(--line)}

/* sections */
.sec{padding:52px 0 60px;border-bottom:1px solid var(--line)}
.sec-h{display:grid;grid-template-columns:52px minmax(0,1fr);gap:0 20px;align-items:baseline;margin-bottom:26px}
.sec-h .mono{color:var(--accent-ink)}
.sec-h h2{font:800 clamp(1.8rem,3vw,2.35rem)/1 var(--display);letter-spacing:-.035em;margin:0}
.sec-h p{grid-column:2;margin:10px 0 0;color:var(--muted);max-width:58ch}

/* lead (featured) entry */
.lead{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:30px;align-items:center;width:100%;padding:0 0 30px;margin:0;border:0;border-bottom:1.5px solid var(--rule);background:none;color:inherit;font:inherit;text-align:left;cursor:pointer}
.lead.noimg{grid-template-columns:minmax(0,1fr)}
.lead.noimg .s{max-width:62ch}
.lead img{display:block;width:100%;aspect-ratio:2/1;object-fit:cover;border-radius:3px}
.lead .t{display:block;font:700 clamp(1.45rem,2.3vw,1.9rem)/1.12 var(--display);letter-spacing:-.025em;margin:10px 0 10px}
.lead .s{display:block;color:var(--muted)}
.go{display:inline-block;margin-top:14px;font-weight:700;color:var(--accent-ink)}
.lead:hover .t,.entry:hover .t{text-decoration:underline;text-decoration-color:var(--accent);text-decoration-thickness:3px;text-underline-offset:5px}

/* numbered index */
.index{list-style:none;margin:0;padding:0}
.entry{display:grid;grid-template-columns:52px minmax(0,1fr) 168px;gap:20px;align-items:start;width:100%;padding:22px 0;border:0;border-bottom:1px solid var(--line);background:none;color:inherit;font:inherit;text-align:left;cursor:pointer}
.entry .num{font:500 .82rem var(--mono);color:var(--muted);padding-top:.4em;transition:color .15s}
.entry:hover .num{color:var(--accent-ink)}
.entry .t{display:block;font:700 1.28rem/1.22 var(--display);letter-spacing:-.018em}
.entry .s{display:block;margin-top:4px;color:var(--muted)}
.tags{display:block;margin-top:10px}
.pv{display:block;opacity:0;transform:translateY(6px);transition:opacity .2s,transform .2s}
.pv img{display:block;width:100%;aspect-ratio:2/1;object-fit:cover;border-radius:3px}
.entry:hover .pv,.entry:focus-visible .pv{opacity:1;transform:none}

/* experience */
.xp{list-style:none;margin:0;padding:0;border-top:1.5px solid var(--rule)}
.xp li{border-bottom:1px solid var(--line)}
.xp summary{display:grid;grid-template-columns:170px minmax(0,1fr) 24px;gap:20px;align-items:baseline;padding:16px 0;cursor:pointer;list-style:none}
.xp summary::-webkit-details-marker{display:none}
.xp .what strong{font-weight:700}
.xp .what span{color:var(--muted)}
.plus{font:500 1.2rem/1 var(--mono);color:var(--accent-ink);transition:transform .2s;justify-self:end}
.xp details[open] .plus{transform:rotate(45deg)}
.xp .body{padding:0 0 20px 190px;max-width:calc(190px + 62ch)}
.xp .body p{margin:0 0 .6em}
.xp .body ul{margin:0;padding-left:18px}
.xp .body li{border:0;margin:4px 0}
.xp .body img{width:100%;max-width:62ch;border-radius:3px;margin-top:12px}
.note{margin:18px 0 0;color:var(--muted)}

/* more about me */
.about{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(0,1fr);gap:44px}
.about.one{grid-template-columns:minmax(0,1fr)}
.about p{margin:0 0 1em;max-width:60ch}
.route{list-style:none;margin:6px 0 26px;padding:0;display:flex;flex-wrap:wrap;gap:4px 0;font-weight:600}
.route li{white-space:nowrap}
.route li:not(:last-child)::after{content:"→";color:var(--accent-ink);padding:0 .45em}
.skills{margin:0}
.skills div{padding:10px 0;border-top:1px solid var(--line)}
.skills dt{margin:0 0 2px}
.skills dd{margin:0;font-size:.95rem}

/* contact */
.mail{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px 18px;align-items:center;padding:20px 0;border-top:1px solid var(--line)}
.mail:first-of-type{border-top:1.5px solid var(--rule)}
.addr{display:block;font:800 clamp(1.2rem,3vw,1.85rem)/1.15 var(--display);letter-spacing:-.025em;word-break:break-all;user-select:all}
.mail .acts{gap:8px}
.copied{font:500 .74rem var(--mono);color:var(--accent-ink);text-transform:uppercase;letter-spacing:.07em;align-self:center}
.elsewhere{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px;padding-top:22px;border-top:1px solid var(--line)}
.quiet{margin-left:8px;color:var(--muted);font-size:.92rem}
footer{display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px;padding:22px 0 48px}

/* detail panels */
dialog{border:0;padding:0;border-radius:4px;max-width:740px;width:calc(100% - 32px);max-height:calc(100% - 32px);background:var(--paper);color:var(--ink);box-shadow:0 30px 80px rgba(0,0,0,.4)}
dialog::backdrop{background:rgba(21,17,13,.66)}
dialog img{display:block;width:100%;aspect-ratio:2/1;object-fit:cover}
.dbody{padding:24px 28px 30px}
.dbody h3{font:800 1.6rem/1.12 var(--display);letter-spacing:-.03em;margin:8px 0 12px}
.dbody h4{margin:22px 0 6px}
.dbody ul{margin:0;padding-left:20px}
.dclose{position:absolute;top:12px;right:12px;width:40px;height:40px;border-radius:50%;border:0;background:var(--ink);color:var(--bg);font-size:1.3rem;line-height:1;cursor:pointer}
.dactions{display:flex;flex-wrap:wrap;gap:10px;margin-top:24px}

@media (max-width:980px){
  .bar-acts{display:none}
  .hero{grid-template-columns:minmax(0,1fr) 280px;gap:40px}
}
/* phone: the bar is just the section links */
@media (max-width:720px){
  html{scroll-padding-top:52px}
  .bar .wrap{height:50px;padding:0}
  .brand{display:none}
  .nav{margin:0;width:100%;overflow-x:auto;scrollbar-width:none;padding:0 20px;gap:20px;-webkit-mask-image:linear-gradient(90deg,#000 86%,transparent);mask-image:linear-gradient(90deg,#000 86%,transparent)}
  .nav::-webkit-scrollbar{display:none}
  .nav a:last-child{padding-right:28px}
  .nav a .n{display:none}
  .hero{grid-template-columns:1fr;gap:24px;padding:24px 0 44px}
  .photo{order:-1}
  .photo img{aspect-ratio:4/3;object-position:var(--focus-phone,var(--focus,50% 30%))}
  .hero h1{margin-bottom:16px}
  .facts{gap:12px 24px}
  .sec{padding:44px 0 48px}
  .sec-h{grid-template-columns:1fr}
  .sec-h p{grid-column:1}
  .lead{grid-template-columns:1fr;gap:16px}
  .lead .s{display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden}
  .entry{grid-template-columns:34px minmax(0,1fr);gap:12px}
  .pv{display:none}
  .about{grid-template-columns:1fr;gap:8px}
  .xp summary{grid-template-columns:minmax(0,1fr) 24px;gap:4px 12px}
  .xp .when{grid-column:1/-1}
  .xp .body{padding-left:0}
  .mail{grid-template-columns:1fr}
  .quiet{margin-left:0;width:100%}
}
"""

# Without JavaScript the detail panels simply show in the page flow at the end.
NOSCRIPT = ("<noscript><style>dialog{display:block;position:static;margin:24px auto;box-shadow:none;"
            "border:1px solid var(--line)}.dclose{display:none}</style></noscript>")

# ?theme=dark or ?theme=light forces a mode (handy for previews and screenshots)
THEME_JS = ("<script>(function(){var t=new URLSearchParams(location.search).get('theme');"
            "if(t==='dark'||t==='light')document.documentElement.setAttribute('data-theme',t);})();</script>")

JS = """
(function(){
  var links=[].slice.call(document.querySelectorAll('.nav a'));
  var map={};links.forEach(function(a){map[a.getAttribute('href').slice(1)]=a;});
  function mark(id){links.forEach(function(a){a.setAttribute('aria-current',map[id]===a?'true':'false');});
    var a=map[id],bar=a&&a.parentNode;if(bar&&bar.scrollWidth>bar.clientWidth)bar.scrollTo({left:a.offsetLeft-20,behavior:'smooth'});}
  if('IntersectionObserver' in window){
    var opts={rootMargin:'-35% 0px -60% 0px'};
    var io=new IntersectionObserver(function(es){es.forEach(function(en){if(en.isIntersecting)mark(en.target.id);});},opts);
    Object.keys(map).forEach(function(id){var s=document.getElementById(id);if(s)io.observe(s);});
    var hero=document.querySelector('.hero');
    if(hero)new IntersectionObserver(function(es){if(es[0].isIntersecting)mark('');},opts).observe(hero);
  }
  window.addEventListener('scroll',function(){if(links.length&&window.innerHeight+window.scrollY>=document.body.scrollHeight-4)mark(links[links.length-1].getAttribute('href').slice(1));},{passive:true});
  document.querySelectorAll('[data-open]').forEach(function(b){b.addEventListener('click',function(){var d=document.getElementById(b.dataset.open);if(d&&d.showModal)d.showModal();});});
  document.querySelectorAll('dialog').forEach(function(d){
    d.addEventListener('click',function(e){if(e.target===d)d.close();});
    d.querySelector('.dclose').addEventListener('click',function(){d.close();});
  });
  document.querySelectorAll('[data-copy]').forEach(function(b){b.addEventListener('click',function(){
    var t=b.dataset.copy,note=document.getElementById(b.dataset.note);
    function done(msg){if(note)note.textContent=msg;}
    if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(t).then(function(){done('Copied');},function(){done('Select the address to copy it');});}
    else done('Select the address to copy it');
  });});
})();
"""

WARNINGS = []


def warn(msg):
    WARNINGS.append(msg)


def e(s):
    return html.escape(str(s), quote=True)


def exists(path):
    return bool(path) and os.path.exists(os.path.join(HERE, path))


def cover(p):
    if p.get("cover"):
        if exists(p["cover"]):
            return p["cover"]
        warn(f'cover not found: {p["cover"]} ({p["title"]})')
        return ""
    if p.get("repo") and exists(f'covers/{p["repo"]}.svg'):
        return f'covers/{p["repo"]}.svg'
    return ""


def project_url(p, d):
    if p.get("url"):
        return p["url"]
    if p.get("repo") and d.get("github_user"):
        return f'https://github.com/{d["github_user"]}/{p["repo"]}'
    return ""


def tagline(ts):
    return f'<span class="tags mono">{" · ".join(e(t) for t in ts)}</span>' if ts else ""


def slug(p):
    return "d-" + re.sub(r"[^a-z0-9]+", "-", (p.get("repo") or p["title"]).lower()).strip("-")


def dialog(p, label, d):
    did = slug(p)
    img = f'<img src="{e(cover(p))}" alt="">' if cover(p) else ""
    built = "".join(f"<li>{e(b)}</li>" for b in p.get("built", []))
    url = project_url(p, d)
    link = (f'<div class="dactions"><a class="btn solid" href="{e(url)}" target="_blank" rel="noopener">'
            f'{e(p.get("link_label") or d.get("project_link_label") or "See the full project")}</a></div>' if url else "")
    detail = p.get("detail") or p.get("summary", "")
    return (f'<dialog id="{did}" aria-labelledby="{did}-t"><button class="dclose" type="button" aria-label="Close">×</button>'
            f'{img}<div class="dbody"><span class="mono">{e(label)}</span><h3 id="{did}-t">{e(p["title"])}</h3>'
            f'<p>{e(detail)}</p>' + (f'<h4 class="mono">{e(d.get("built_label", "What I did"))}</h4><ul>{built}</ul>' if built else "")
            + tagline(p.get("tags", [])) + link + "</div></dialog>")


def section(sid, n, title, intro, body):
    return (f'<section class="sec" id="{sid}" aria-labelledby="{sid}-h"><header class="sec-h">'
            f'<span class="mono">{n:02d}</span><h2 id="{sid}-h">{e(title)}</h2>'
            + (f"<p>{e(intro)}</p>" if intro else "") + f"</header>{body}</section>")


def work_section(n, s, d):
    """A numbered index; the featured project leads."""
    projects = sorted(s["projects"], key=lambda p: not p.get("featured"))
    if sum(1 for p in projects if p.get("featured")) > 1:
        warn(f'section "{s["title"]}" has more than one featured project; only the first leads')
    body, dialogs, items = "", [], []
    for i, p in enumerate(projects, 1):
        num = f"{i:02d}"
        did = slug(p)
        dialogs.append(dialog(p, f'{s["title"]} · {num}', d))
        if i == 1 and p.get("featured"):
            c = cover(p)
            img = f'<img src="{e(c)}" alt="">' if c else ""
            body += (f'<button class="lead{"" if c else " noimg"}" type="button" data-open="{did}" aria-haspopup="dialog">'
                     f'{img}<span><span class="mono">{num} · Featured</span>'
                     f'<span class="t">{e(p["title"])}</span><span class="s">{e(p.get("detail") or p.get("summary", ""))}</span>'
                     f'{tagline(p.get("tags", []))}<span class="go">Read more →</span></span></button>')
            continue
        pv = f'<span class="pv" aria-hidden="true"><img src="{e(cover(p))}" alt="" loading="lazy"></span>' if cover(p) else ""
        items.append(f'<li><button class="entry" type="button" data-open="{did}" aria-haspopup="dialog">'
                     f'<span class="num">{num}</span><span><span class="t">{e(p["title"])}</span>'
                     f'<span class="s">{e(p.get("summary", ""))}</span>{tagline(p.get("tags", []))}</span>{pv}</button></li>')
    if items:
        body += f'<ol class="index">{"".join(items)}</ol>'
    return section(s["id"], n, s["title"], s.get("intro", ""), body), dialogs, len(projects)


REQUIRED = ["name", "short_name", "headline", "intro", "emails"]


def validate(d):
    missing = [k for k in REQUIRED if not d.get(k)]
    if missing:
        sys.exit(f"projects.json is missing: {', '.join(missing)}")
    for s in d.get("sections", []):
        s.setdefault("id", s.get("tab") or re.sub(r"[^a-z0-9]+", "-", s["title"].lower()).strip("-"))
        for p in s.get("projects", []):
            if not p.get("title"):
                sys.exit(f'a project in section "{s["title"]}" has no title')
    for k in ("photo", "photo_wide"):
        if d.get(k) and not exists(d[k]):
            warn(f"{k} not found: {d[k]}")
    for x in d.get("experience", []):
        for g in x.get("gallery", []):
            if not exists(g):
                warn(f'gallery photo not found: {g} ({x.get("org")})')
    # Leftovers from the example file. The page must only say true things about the person.
    blob = json.dumps(d, ensure_ascii=False)
    for marker in ("TODO", "example.com", "Jo Example", "Example University", "placeholder"):
        if marker.lower() in blob.lower():
            warn(f'"{marker}" is still in projects.json: replace example content with the person\'s real details')
    try:
        accent_tokens(d.get("accent"))
    except ValueError as err:
        sys.exit(f"accent: {err}")


def main():
    check_only = "--check" in sys.argv
    d = json.load(open(os.path.join(HERE, "projects.json"), encoding="utf-8"))
    validate(d)

    # resumes keep fixed file names; ?v= changes with the contents so nobody gets a stale copy
    resumes = []
    for r in d.get("resumes", []):
        if not exists(r["file"]):
            warn(f'resume not found, left out: {r["file"]}')
            continue
        with open(os.path.join(HERE, r["file"]), "rb") as f:
            v = hashlib.sha1(f.read()).hexdigest()[:8]
        resumes.append({**r, "href": f'{r["file"]}?v={v}'})
    if check_only:
        for w in WARNINGS:
            print("warning:", w)
        print("ok" if not WARNINGS else f"{len(WARNINGS)} warning(s)")
        return

    cv = resumes[0]["href"] if resumes else ""
    user, domain = d["emails"][0]["address"].split("@")
    mailto = f"mailto:{e(user)}&#64;{e(domain)}"
    resume_btn = f'<a class="btn" href="{e(cv)}" target="_blank" rel="noopener">Resume</a>' if cv else ""

    sections, dialogs, nav = [], [], []
    n = 0

    # the work: one numbered index per section
    for s in d.get("sections", []):
        if not s.get("projects"):
            continue
        n += 1
        html_, dls, count = work_section(n, s, d)
        sections.append(html_)
        dialogs += dls
        nav.append((s["id"], s.get("nav") or s["title"], f"{count:02d}"))

    # experience, short; the resume has the full story
    if d.get("experience"):
        n += 1
        rows = ""
        for x in d["experience"]:
            paras = "".join(f"<p>{e(p)}</p>" for p in x.get("detail", []))
            bl = "".join(f"<li>{e(b)}</li>" for b in x.get("bullets", []))
            gal = "".join(f'<img src="{e(g)}" alt="{e(x["org"])}" loading="lazy">' for g in x.get("gallery", []) if exists(g))
            rows += (f'<li><details><summary><span class="when mono">{e(x.get("when", ""))}</span>'
                     f'<span class="what"><strong>{e(x["role"])}</strong> <span>· {e(x["org"])}</span></span>'
                     f'<span class="plus" aria-hidden="true">+</span></summary>'
                     f'<div class="body">{paras}' + (f"<ul>{bl}</ul>" if bl else "") + gal + "</div></details></li>")
        cv_note = (f'<p class="note">The short version. The full story is in my '
                   f'<a href="{e(cv)}" target="_blank" rel="noopener">resume</a>.</p>') if cv else ""
        sections.append(section("experience", n, "Experience", "", f'<ol class="xp">{rows}</ol>{cv_note}'))
        nav.append(("experience", "Experience", ""))

    # more about me
    if d.get("about") or d.get("places") or d.get("skills"):
        n += 1
        paras = "".join(f"<p>{e(p)}</p>" for p in d.get("about", []))
        side = ""
        if d.get("places"):
            side += (f'<p class="mono">{e(d.get("places_label", "Where I have lived and worked"))}</p>'
                     '<ol class="route">' + "".join(f"<li>{e(p)}</li>" for p in d["places"]) + "</ol>")
        if d.get("skills"):
            side += '<p class="mono">Skills</p><dl class="skills">' + "".join(
                f'<div><dt class="mono">{e(s["name"])}</dt><dd>{e(s["detail"])}</dd></div>' for s in d["skills"]) + "</dl>"
        cols = [c for c in (paras, side) if c]
        about = f'<div class="about{"" if len(cols) == 2 else " one"}">' + "".join(f"<div>{c}</div>" for c in cols) + "</div>"
        sections.append(section("about", n, "More about me", "", about))
        nav.append(("about", "About", ""))

    # contact: email first; other links stay quiet
    n += 1
    mails = ""
    for i, m in enumerate(d["emails"]):
        u, dom = m["address"].split("@")
        mails += (f'<div class="mail"><div><span class="mono">{e(m.get("label", "Email"))}</span>'
                  f'<span class="addr">{e(u)}&#64;{e(dom)}</span></div>'
                  f'<div class="acts"><a class="btn solid" href="mailto:{e(u)}&#64;{e(dom)}">Email me</a>'
                  f'<button class="btn" type="button" data-copy="{e(m["address"])}" data-note="copy-note-{i}">Copy</button>'
                  f'<span class="copied" id="copy-note-{i}" aria-live="polite"></span></div></div>')
    elsewhere = ""
    if resumes or d.get("links"):
        elsewhere = ('<div class="elsewhere">'
                     + "".join(f'<a class="btn" href="{e(r["href"])}" target="_blank" rel="noopener">{e(r["label"])}</a>' for r in resumes)
                     + "".join(f'<a class="quiet" href="{e(l["url"])}" target="_blank" rel="noopener">Also on {e(l["label"])}</a>'
                               for l in d.get("links", []))
                     + "</div>")
    default_intro = ("Email is the best way to reach me. Either address works." if len(d["emails"]) > 1
                     else "Email is the best way to reach me.")
    sections.append(section("contact", n, "Contact", d.get("contact_intro", default_intro), mails + elsewhere))
    nav.append(("contact", "Contact", ""))

    navhtml = "".join(f'<a href="#{t}">{e(l)}' + (f'<span class="n">{c}</span>' if c else "") + "</a>" for t, l, c in nav)
    # "Maria (Mia) Lopez" puts the nickname in the accent color
    m = re.match(r"(.*?)\s*(\([^)]*\))\s*(.*)", d["name"])
    name_html = (f'{e(m.group(1))} <span class="nick">{e(m.group(2))}</span> {e(m.group(3))}' if m else e(d["name"]))
    style = "".join(f"{k}:{e(d[j])};" for k, j in (("--focus", "photo_focus"), ("--focus-phone", "photo_focus_phone")) if d.get(j))
    style = f' style="{style}"' if style else ""
    # a tall crop for desktop; phones show the wider shot (photo_wide) if there is one
    wide = (f'<source media="(max-width:720px)" srcset="{e(d["photo_wide"])}">' if exists(d.get("photo_wide")) else "")
    has_photo = exists(d.get("photo"))
    photo = (f'<figure class="photo"{style}><picture>{wide}<img src="{e(d["photo"])}" alt="{e(d["short_name"])}"></picture></figure>'
             if has_photo else "")
    facts = ('<dl class="facts">' + "".join(
        f'<div><dt class="mono">{e(f["label"])}</dt><dd>{e(f["value"])}</dd></div>' for f in d.get("facts", [])) + "</dl>"
             if d.get("facts") else "")
    avail = f'<p class="avail">{e(d["open_to"])}</p>' if d.get("open_to") else ""
    first = nav[0]
    cta = d.get("hero_cta") or (f'See my {first[1].lower()} ↓' if first[0] != "contact" else "Get in touch ↓")
    site = d.get("site_url", "").rstrip("/")
    og_img = (f'<meta property="og:image" content="{e(site + "/" + d["photo"])}">' if site and has_photo else "")
    canon = f'<link rel="canonical" href="{e(site)}/">' if site else ""
    footer_right = f'<span>{e(d["footer"])}</span>' if d.get("footer") else ""

    page = f"""<!doctype html>
<html lang="{e(d.get("lang", "en"))}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{e(d["short_name"])} · {e(d["headline"])}</title>
<meta name="description" content="{e(d["headline"])}. {e(d.get("open_to", ""))}">
<meta property="og:title" content="{e(d["short_name"])} · {e(d["headline"])}">
<meta property="og:description" content="{e(d["intro"])}">
<meta property="og:type" content="website">
{og_img}{canon}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400..800&family=IBM+Plex+Mono:wght@500&display=swap">
{THEME_JS}
<style>{tokens_css(d.get("accent"))}{CSS}</style>
{NOSCRIPT}
</head>
<body>
<a class="skip" href="#{first[0]}">Skip to the content</a>
<header class="bar"><div class="wrap">
<a class="brand" href="#top">{e(d["short_name"])}</a>
<nav class="nav" aria-label="Sections">{navhtml}</nav>
<div class="bar-acts">{resume_btn}<a class="btn solid" href="{mailto}">Email</a></div>
</div></header>
<main class="wrap" id="top">
<div class="hero{"" if has_photo else " nophoto"}">
<div>
<h1>{name_html}</h1>
<p class="intro">{e(d["intro"])}</p>
{facts}
{avail}
<div class="acts"><a class="btn solid" href="#{first[0]}">{e(cta)}</a>{resume_btn}<a class="btn" href="{mailto}">Email me</a></div>
</div>
{photo}
</div>
{"".join(sections)}
<footer class="mono"><span>© {datetime.date.today().year} {e(d["short_name"])}</span>{footer_right}</footer>
</main>
{"".join(dialogs)}
<script>{JS}</script>
</body>
</html>
"""
    open(os.path.join(HERE, "index.html"), "w", encoding="utf-8").write(page)
    for w in WARNINGS:
        print("warning:", w)
    print(f"wrote index.html ({len(sections)} sections, {len(dialogs)} detail panels)")


if __name__ == "__main__":
    main()
