#!/usr/bin/env python3
"""One page per song: songs/<slug>.html (added 12/14/2026).

Stdlib only: build_site.py (local) and ci_build.py (the site repo's daily GitHub
Action) both call build(), so a song page always carries the same numbers as its
card. assign_slugs() runs first, before the catalog is injected into index.html,
because the cards link to these pages.

Page layout (Ronjan, 12/14/2026): title on top; video left, write-up then details
right; Platform / Views / Likes table at the bottom with each platform's link
icon in its row, grayed until posted. Phone: title, video, details, write-up, table.
The header is lifted from catalog_template.html so the nav can't drift."""
from __future__ import annotations

import html
import re
import shutil
import unicodedata
import urllib.parse
from pathlib import Path

SITE = "https://mariopaintmusicguy.com"
COLORS = ["blue", "pink", "gold", "mint", "purple"]

YT = ('<svg viewBox="0 0 28 20" width="30" height="22" aria-hidden="true"><rect width="28" height="20" rx="5.5" '
      'fill="#ff0000"/><path d="M11 5.5v9l8-4.5z" fill="#fff"/></svg>')
ICON = {
    "short": '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><rect x="4.5" y="1" width="15" height="22" rx="5.5" fill="#ff0033" transform="rotate(-20 12 12)"/><path d="M9.5 7.6v8.8l7-4.4z" fill="#fff"/></svg>',
    "ig": '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><defs><linearGradient id="igg" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#feda75"/><stop offset=".35" stop-color="#fa7e1e"/><stop offset=".6" stop-color="#d62976"/><stop offset="1" stop-color="#4f5bd5"/></linearGradient></defs><rect x="1.5" y="1.5" width="21" height="21" rx="6" fill="url(#igg)"/><rect x="6" y="6" width="12" height="12" rx="4" fill="none" stroke="#fff" stroke-width="1.8"/><circle cx="12" cy="12" r="2.8" fill="none" stroke="#fff" stroke-width="1.8"/><circle cx="17.2" cy="6.8" r="1.1" fill="#fff"/></svg>',
    "fb": '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="#1877f2"/><path d="M13.4 23v-8.1h2.6l.4-3h-3V10c0-.9.3-1.5 1.5-1.5h1.6V5.8c-.3 0-1.2-.1-2.3-.1-2.3 0-3.8 1.4-3.8 3.9v2.3H7.8v3h2.6V23z" fill="#fff"/></svg>',
}

# 12/14/2026: icons for the "Original" line (originals.json picks)
OICON = {
    "ytm": '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="#ff0000"/><circle cx="12" cy="12" r="6.2" fill="none" stroke="#fff" stroke-width="1.4"/><path d="M10.2 9v6l5-3z" fill="#fff"/></svg>',
    "ytv": '<svg viewBox="0 0 28 20" width="22" height="16" aria-hidden="true"><rect width="28" height="20" rx="5.5" fill="#ff0000"/><path d="M11 5.5v9l8-4.5z" fill="#fff"/></svg>',
    "nm": '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><rect x="1" y="1" width="22" height="22" rx="6" fill="#e60012"/><path d="M15.5 5.5v9.2a2.6 2.6 0 1 1-1.4-2.3V8.2l-4.6 1.2v6.8a2.6 2.6 0 1 1-1.4-2.3V7.6z" fill="#fff"/></svg>',
    "sp": '<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="#1db954"/><path d="M6.5 9.3c3.8-1.1 8-.8 11.2 1M7.2 12.4c3.1-.9 6.5-.6 9.2.9M7.9 15.3c2.5-.7 5.1-.5 7.2.7" fill="none" stroke="#fff" stroke-width="1.5" stroke-linecap="round"/></svg>',
}
OLABEL = {"ytm": "YouTube Music", "ytv": "YouTube", "nm": "Nintendo Music", "sp": "Spotify"}

e = lambda s: html.escape(str(s or ""), quote=True)


def clean_title(t):
    t = re.sub(r"\s*[\(\[](feat\.?|ft\.?|from|with)\b[^\)\]]*[\)\]]", "", t or "", flags=re.I)
    return re.sub(r"\s+", " ", t).strip()


ORIG_STYLE = "compact"   # "compact" (small thumb + text, expands on play) or "full" (column-wide player)


def yt_id(o):
    m = re.search(r"(?:v=|youtu\.be/)([\w-]{11})", o.get("url") or "")
    return m.group(1) if m and o.get("embed", True) and o.get("src") in ("ytm", "ytv") else ""


def original_text(o):
    src = o.get("src") or "ytv"
    by = ", ".join((o.get("by") or "").split(", ")[:2]) if src in ("ytm", "sp") else (o.get("game") or "")
    return e(clean_title(o.get("title"))), e(by)


def original_embeds(c):
    """12/14/2026: small click-to-play YouTube embeds for originals that allow embedding."""
    cards = []
    for o in c.get("originals") or []:
        vid = yt_id(o)
        if not vid:
            continue
        t, by = original_text(o)
        lbl = OLABEL.get(o.get("src"), "YouTube")
        oby = f'<span class="oby">{by}</span>' if by else ""
        sp = (f'<a class="osrc" href="{e(o["spotify"])}" target="_blank" rel="noopener"><span class="oi">{OICON["sp"]}</span>Spotify &#8599;</a>'
              if str(o.get("spotify", "")).startswith("https://open.spotify.com/") else "")
        cards.append(f'<div class="ocard"><div class="thumb oplay" data-id="{vid}"><img src="https://i.ytimg.com/vi/{vid}/mqdefault.jpg" alt="" loading="lazy">'
                     f'<div class="play"><span>&#9654;</span></div></div>'
                     f'<div class="ometa"><span class="otitle">{t}</span>{oby}'
                     f'<span class="olinks"><a class="osrc" href="{e(o["url"])}" target="_blank" rel="noopener"><span class="oi">{OICON.get(o.get("src"), OICON["ytv"])}</span>{lbl} &#8599;</a>{sp}</span></div></div>')
    if not cards:
        return ""
    return "".join(cards)


def original_links(c):
    out = []
    for o in c.get("originals") or []:
        if not str(o.get("url", "")).startswith("https://") or yt_id(o):
            continue
        src = o.get("src") or "ytv"
        by = ", ".join((o.get("by") or "").split(", ")[:2]) if src in ("ytm", "sp") else (o.get("game") or "")
        text = e(clean_title(o.get("title"))) + (f'<span class="ob">{e(by)}</span>' if by else "")
        out.append(f'<a class="orig" href="{e(o["url"])}" target="_blank" rel="noopener" title="{OLABEL.get(src, "Open")}">'
                   f'<span class="oi">{OICON.get(src, OICON["ytv"])}</span><span class="ot">{text}<span class="oa">&#8599;</span></span></a>')
    return "".join(out)


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def assign_slugs(cat: list[dict]) -> None:
    """Stable, unique slug per song from its full title; regId breaks any tie."""
    seen = set()
    for c in sorted(cat, key=lambda c: (c.get("published") or "", c["regId"])):
        s = slugify(c.get("song", "")) or c["regId"].lower()
        if s in seen:
            s = f"{s}-{c['regId'].lower()}"
        seen.add(s)
        c["slug"] = s


def song_colors(cat):
    """Same rotation as SONGCOLOR in catalog_template.html."""
    order = sorted(cat, key=lambda c: (c.get("recorded") or "", c.get("published") or "", c["regId"]))
    return {c["regId"]: COLORS[i % 5] for i, c in enumerate(order)}


def fmt_d(s):
    if not s:
        return ""
    y, m, d = s.split("-")
    return f"{int(m)}/{int(d)}/{y}"


def num(n):
    return f"{n:,}" if isinstance(n, int) else "-"


def blurb_html(text):
    out = []
    for para in re.split(r"\n\s*\n", (text or "").strip()):
        if not para.strip():
            continue
        p = e(para.strip()).replace("\n", "<br>")
        p = re.sub(r"(https?://[^\s<]+)", r'<a href="\1" target="_blank" rel="noopener">\1</a>', p)
        out.append(f'<p class="blurb">{p}</p>')
    return "".join(out)


def header_from(template: str) -> str:
    """The site header from catalog_template.html, re-pointed one folder up."""
    h = template[template.index("<header>"):template.index("</header>") + len("</header>")]
    h = h.replace(' aria-current="page"', "").replace('src="./avatar.png"', 'src="../avatar.png"')
    h = h.replace('src="img/', 'src="../img/')
    return re.sub(r'class="tab" href="([^"/:]+\.html)"', r'class="tab" href="../\1"', h)


def theme_script(template: str) -> str:
    i = template.index('<script>\ndocument.getElementById("themeToggle")')
    return template[i:template.index("</script>", i) + len("</script>")]


def tag_link(param, value):
    return f'<a class="pill" href="../index.html?{urllib.parse.urlencode({param: value})}">{e(value)}</a>'


def page(c, color, header, theme, version):
    rid = c["regId"]
    tv = (c.get("regViews") or 0) + (c.get("shortViews") or 0) + (c.get("reelViews") or 0)
    tl = (c.get("regLikes") or 0) + (c.get("shortLikes") or 0) + (c.get("reelLikes") or 0)
    urls = {"yt": f"https://www.youtube.com/watch?v={rid}",
            "short": f"https://www.youtube.com/shorts/{c['shortId']}" if c.get("shortId") else "",
            "ig": c.get("igUrl") or "", "fb": c.get("fbUrl") or ""}
    pub = lambda k: (c.get("published"), False) if k == "yt" else (c.get(k + "Date"), bool(c.get(k + "Sched")))
    rows = [("yt", "YouTube video"), ("short", "YouTube Short"), ("ig", "Instagram Reel"), ("fb", "Facebook Reel")]
    rows = rows[:3]   # 12/18/2026: Facebook row hidden while FB posting is paused; delete this line to bring it back

    def when(k):
        d, sched = pub(k)
        if urls[k] and k != "yt":
            sched = False
        if not d:
            return "-"
        return f'<span class="sched">Scheduled {fmt_d(d)}</span>' if sched else fmt_d(d)

    def plat(k, label):
        icon = YT if k == "yt" else ICON[k]
        if urls[k]:
            ttl = "Open on YouTube" if k == "yt" else label
            return (f'<a class="plat" href="{e(urls[k])}" target="_blank" rel="noopener" title="{ttl}">'
                    f'<span class="pi">{icon}</span>{label}</a>')
        sh = " sh" if k == "short" else ""
        return f'<span class="plat off{sh}" title="Not posted yet"><span class="pi">{icon}</span>{label}</span>'

    trs = "".join(f"<tr><td>{plat(k, lab)}</td><td>{when(k)}</td></tr>" for k, lab in rows)
    a, s = c.get("artist") or "", c.get("source") or ""
    by = " &middot; ".join(e(x) for x in [a, s if s.lower() != a.lower() else ""] if x)
    details = [("Recorded", e(fmt_d(c.get("recorded")))), ("Published", e(fmt_d(c.get("published"))))]
    if c.get("decade"):
        details.append(("Decade", tag_link("decade", c["decade"])))
    if c.get("genres"):
        details.append(("Genre", "".join(tag_link("genre", g) for g in c["genres"])))
    if c.get("collections"):
        details.append(("Collection", "".join(tag_link("collection", x) for x in c["collections"])))
    if c.get("franchises"):
        details.append(("Franchise / Artist", "".join(tag_link("franchise", x) for x in c["franchises"])))
    orig = original_embeds(c) + original_links(c)
    if orig:
        details.append(("Original", orig))
    cls = lambda k: ' class="odt"' if k == "Original" else ""
    dcls = lambda k: ' class="odd"' if k == "Original" else ""
    dl = "".join(f"<dt{cls(k)}>{k}</dt><dd{dcls(k)}>{v}</dd>" for k, v in details if v)
    desc = re.sub(r"\s+", " ", c.get("blurb") or "").strip()
    desc = desc if len(desc) <= 200 else desc[:197].rsplit(" ", 1)[0] + "..."
    title = c.get("song") or c.get("name") or rid
    img = f"https://i.ytimg.com/vi/{rid}/maxresdefault.jpg"
    url = f"{SITE}/songs/{c['slug']}.html"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} &middot; Mario Paint Music Guy</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="video.other">
<meta property="og:site_name" content="Mario Paint Music Guy">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:image" content="{img}">
<meta property="og:url" content="{url}">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="../style.css?v={version}">
<script>
(function () {{
  var saved = localStorage.getItem("theme");
  if (saved === "light" || saved === "dark") {{
    document.documentElement.dataset.theme = saved;
  }}
}})();
</script>
</head>
<body>
{header}
<main class="wrap song">
<a class="back" href="../index.html">&#8592; All songs</a>
<div class="sgrid">
 <div class="st"><h2 class="nc-{color}">{e(c.get("name") or title)}</h2>{f'<p class="sby">{by}</p>' if by else ""}</div>
 <div class="pl"><div class="thumb player" data-id="{rid}"><img src="{img}" onerror="this.onerror=null;this.src='https://i.ytimg.com/vi/{rid}/hqdefault.jpg'" alt=""><span class="views">&#9654; {tv:,} &middot; &#9829; {tl:,}</span><div class="play"><span>&#9654;</span></div></div></div>
 <div class="sd">{blurb_html(c.get("blurb"))}<dl class="sdl">{dl}</dl></div>
 <div class="ss"><table class="ptable"><thead><tr><th>Platform</th><th>Published</th></tr></thead><tbody>{trs}</tbody><tfoot><tr><td>Total</td><td>&#9654; {tv:,} &middot; &#9829; {tl:,}</td></tr></tfoot></table></div>
</div>
</main>
<footer>&copy; Mario Paint Music Guy &middot; <a href="https://www.youtube.com/@MarioPaintMusicGuy" target="_blank" rel="noopener">YouTube</a></footer>
<script>
document.querySelectorAll(".thumb").forEach(t=>t.onclick=()=>{{
  t.closest(".ocard")?.classList.add("open");
  t.innerHTML=`<iframe src="https://www.youtube-nocookie.com/embed/${{t.dataset.id}}?autoplay=1&rel=0" allow="autoplay; encrypted-media; fullscreen" allowfullscreen></iframe>`;
}});
</script>
{theme}
</body>
</html>
"""


def build(cat: list[dict], template: str, out_dir: Path, version: str) -> int:
    """Rewrite out_dir/songs/ from scratch so renamed or removed songs leave no stale page."""
    if "slug" not in (cat[0] if cat else {}):
        assign_slugs(cat)
    songs = out_dir / "songs"
    if songs.exists():
        shutil.rmtree(songs)
    songs.mkdir(parents=True)
    header, theme, colors = header_from(template), theme_script(template), song_colors(cat)
    for c in cat:
        (songs / f"{c['slug']}.html").write_text(page(c, colors[c["regId"]], header, theme, version), encoding="utf-8")
    return len(cat)
