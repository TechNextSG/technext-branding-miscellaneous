#!/usr/bin/env python3
"""TechNext Marketing Materials - build script (Dec 2026).

Builds every print file (PDF/PNG/SVG) with headless Chrome + PyMuPDF.
Binaries are built on LOCAL disk (OUT), then copied to this folder and to the
Drive print folder with md5 verification (python build.py publish).

  python build.py all        # build every item into OUT
  python build.py cards lanyard garments banners
  python build.py page       # write index.html
  python build.py check      # PDF page-size check
  python build.py publish    # copy to repo folder + Drive, md5-verify
"""
import sys, os, re, json, shutil, hashlib, subprocess, math
from pathlib import Path
import fitz  # PyMuPDF
import segno
from PIL import Image

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
BC = REPO / "business-cards"
OUT = Path(os.environ.get("TN_OUT", r"C:\Users\leuss\ClaudeWork\qa\pia-dec01\materials"))
WORK, FILES, IMG, SRC = OUT / "work", OUT / "files", OUT / "img", OUT / "src"
FONTS = HERE / "fonts"
DRIVE_DIR = Path(r"G:\Shared drives\Marketing\02. TechNext Folder\40. TechNext Print Materials (Dec 2026)")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
for d in (WORK, FILES, IMG, SRC):
    d.mkdir(parents=True, exist_ok=True)

BLUE, DEEP, LIGHT, PALE, WASH, INK = "#3167CA", "#1E4691", "#6FA0F5", "#DDE7F8", "#EAF0FB", "#1F1F3D"
MM_PER_PX = 25.4 / 96
FOOTNOTE = "*5 Days is for standard technical deployments with clean, reconciled data ledgers."  # copied from technext.asia home, 1 Dec 2026
DISCLAIMER = "TechNext is not affiliated with the BIR."

# ------------------------------------------------------------------ sources
def load_logos():
    for n in ("logo-h.svg", "logo-h-white.svg", "plane-white.svg"):
        shutil.copyfile(BC / n, SRC / n)
    w = (SRC / "logo-h-white.svg").read_text(encoding="utf8")
    blue = w.replace('fill="#fff"', f'fill="{BLUE}"')
    (SRC / "logo-h-blue-solid.svg").write_text(blue, encoding="utf8")
    p = (SRC / "plane-white.svg").read_text(encoding="utf8")
    (SRC / "plane-blue-solid.svg").write_text(p.replace('fill="#fff"', f'fill="{BLUE}"'), encoding="utf8")
    # static instances of the two variable fonts so Chrome embeds real TrueType (not Type3) in the PDFs
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    for fam, pre, src, ws in (("pj", "PlusJakartaSans", "plus-jakarta-sans-latin.woff2", (600, 700, 800)), ("in", "Inter", "inter-latin.woff2", (400, 500, 600, 700))):
        for w in ws:
            dst = SRC / f"{pre}-{w}.ttf"
            if not dst.exists():
                f = instancer.instantiateVariableFont(TTFont(FONTS / src), {"wght": w}); f.flavor = None; f.save(dst)

def uri(name):
    return (SRC / name).resolve().as_uri()

def inline_svg(name, w=None, h=None, fill=None, cls=""):
    """inline <svg> markup of a logo, optionally sized (css string) and recoloured"""
    t = (SRC / name).read_text(encoding="utf8")
    if fill:
        t = re.sub(r'fill="(?!none|url)[^"]*"', f'fill="{fill}"', t)
    style = ""
    if w: style += f"width:{w};"
    if h: style += f"height:{h};"
    return t.replace("<svg ", f'<svg class="{cls}" style="{style}display:block" ', 1)

def qr_path(text, ecc="m"):
    q = segno.make(text, error=ecc, micro=False)
    m = q.matrix
    n = len(m)
    d = "".join(f"M{c} {r}h1v1h-1z" for r in range(n) for c in range(n) if m[r][c])
    return n, d

def qr_svg(text, color=INK, ecc="m"):
    n, d = qr_path(text, ecc)
    return f'<svg viewBox="0 0 {n} {n}" shape-rendering="crispEdges" style="width:100%;height:100%;display:block"><path fill="{color}" d="{d}"/></svg>'

# ------------------------------------------------------------------ chrome / pdf
BASE_CSS = """
%s
*{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}
html,body{margin:0;padding:0}
:root{--blue:#3167CA;--deep:#1E4691;--light:#6FA0F5;--pale:#DDE7F8;--wash:#EAF0FB;--ink:#1F1F3D;--body:#4C4C63;
  --font-display:"Plus Jakarta Sans",Inter,sans-serif;--font-body:Inter,sans-serif}
body{font-family:var(--font-body);color:var(--ink)}
.pg{position:relative;overflow:hidden;break-after:page;page-break-after:always}
.pg:last-child{break-after:auto;page-break-after:auto}
"""

def base_css():
    ff = ""
    for fam, pre, ws in (("Plus Jakarta Sans", "PlusJakartaSans", (600, 700, 800)), ("Inter", "Inter", (400, 500, 600, 700))):
        for w in ws:
            ff += f'@font-face{{font-family:"{fam}";src:url({uri(f"{pre}-{w}.ttf")}) format("truetype");font-weight:{w}}}' + chr(10)
    return BASE_CSS % ff

def doc(pages, w_mm, h_mm, css="", bg="transparent"):
    pg = "".join(f'<section class="pg" style="width:{w_mm}mm;height:{h_mm}mm;background:{bg}">{p}</section>' for p in pages)
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>@page{{size:{w_mm}mm {h_mm}mm;margin:0}}'
            f'{base_css()}{css}</style></head><body>{pg}</body></html>')

def chrome_pdf_pages(pages, w_mm, h_mm, css, pdf_path, tag, bg="transparent"):
    """one Chrome run per page (multi-page runs clip the first page in some cases), merged with PyMuPDF"""
    if len(pages) == 1:
        return chrome_pdf(doc(pages, w_mm, h_mm, css, bg), pdf_path, tag)
    out = fitz.open()
    for i, p in enumerate(pages):
        tmp = WORK / f"{tag}-p{i}.pdf"
        chrome_pdf(doc([p], w_mm, h_mm, css, bg), tmp, f"{tag}-p{i}")
        s = fitz.open(str(tmp)); out.insert_pdf(s); s.close()
    out.save(str(pdf_path)); out.close()

def chrome_pdf(html, pdf_path, tag):
    hp = WORK / f"{tag}.html"
    hp.write_text(html, encoding="utf8")
    prof = WORK / "chrome-profile"
    cmd = [CHROME, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
           "--allow-file-access-from-files", "--no-pdf-header-footer", "--print-to-pdf-no-header",
           "--run-all-compositor-stages-before-draw", "--virtual-time-budget=8000",
           f"--user-data-dir={prof}", f"--print-to-pdf={pdf_path}", hp.resolve().as_uri()]
    if Path(pdf_path).exists(): Path(pdf_path).unlink()
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    assert Path(pdf_path).exists(), f"no pdf for {tag}"

def pdf_png(pdf, out, dpi, page=0, alpha=False, clip_mm=None):
    d = fitz.open(str(pdf))
    pg = d[page]
    clip = None
    if clip_mm:
        x0, y0, x1, y1 = [v / 25.4 * 72 for v in clip_mm]
        clip = fitz.Rect(x0, y0, x1, y1)
    pix = pg.get_pixmap(dpi=dpi, alpha=alpha, clip=clip)
    mode = "RGBA" if alpha else "RGB"
    im = Image.frombytes(mode, (pix.width, pix.height), pix.samples)
    im.save(str(out), dpi=(dpi, dpi), optimize=True)
    d.close()

def pdf_svg(pdf, out, page=0, mm_size=None):
    d = fitz.open(str(pdf))
    svg = d[page].get_svg_image(text_as_path=True)
    if mm_size:
        w, h = mm_size
        svg = re.sub(r'(<svg[^>]*?)width="[^"]*"', rf'\1width="{w}mm"', svg, count=1)
        svg = re.sub(r'(<svg[^>]*?)height="[^"]*"', rf'\1height="{h}mm"', svg, count=1)
    Path(out).write_text(svg, encoding="utf8")
    d.close()
    return svg

MARK_CSS = ".m{position:absolute;background:#000}"

def marks(ox, oy, tw, th, gap=3.0, ln=5.0, wd=0.1):
    """crop marks around a trim box at (ox,oy) size tw x th (mm)"""
    out = []
    for cx in (ox, ox + tw):
        for cy in (oy, oy + th):
            left = cx < ox + tw / 2
            top = cy < oy + th / 2
            # horizontal mark
            hx = (cx - gap - ln) if left else (cx + gap)
            out.append(f'<i class="m" style="left:{hx}mm;top:{cy - wd/2}mm;width:{ln}mm;height:{wd}mm"></i>')
            vy = (cy - gap - ln) if top else (cy + gap)
            out.append(f'<i class="m" style="left:{cx - wd/2}mm;top:{vy}mm;width:{wd}mm;height:{ln}mm"></i>')
    return "".join(out)

def build_print(tag, arts, tw, th, css="", bleed=3.0, margin=None, mk=None):
    """arts: list of fn(bleed_mm)->html of a box (tw+2b) x (th+2b) mm.
    Produces <tag>-print.pdf (bleed + crop marks) and <tag>-bleed.pdf (bleed only)."""
    M = margin if margin is not None else bleed + 6.0
    pw, ph = tw + 2 * M, th + 2 * M
    pages = []
    for a in arts:
        pages.append(f'<div style="position:absolute;left:{M-bleed}mm;top:{M-bleed}mm;width:{tw+2*bleed}mm;height:{th+2*bleed}mm;overflow:hidden">{a(bleed)}</div>'
                     + marks(M, M, tw, th, **(mk or {})))
    pdf_print = WORK / f"{tag}-print.pdf"
    chrome_pdf_pages(pages, round(pw, 3), round(ph, 3), css + MARK_CSS, pdf_print, tag + "-print")
    pages2 = [f'<div style="position:absolute;left:0;top:0;width:{tw+2*bleed}mm;height:{th+2*bleed}mm;overflow:hidden">{a(bleed)}</div>' for a in arts]
    pdf_bleed = WORK / f"{tag}-bleed.pdf"
    chrome_pdf_pages(pages2, round(tw + 2 * bleed, 3), round(th + 2 * bleed, 3), css, pdf_bleed, tag + "-bleed")
    return pdf_print, pdf_bleed

EXPECT = {}   # pdf name -> (w_mm, h_mm, pages)
def expect(path, w, h, pages=1):
    EXPECT[str(path)] = (w, h, pages)

def save_expect():
    (OUT / "expect.json").write_text(json.dumps(EXPECT, indent=1))

def load_expect():
    global EXPECT
    p = OUT / "expect.json"
    if p.exists(): EXPECT.update(json.loads(p.read_text()))

def cp(src, name):
    dst = FILES / name
    shutil.copyfile(src, dst)
    return dst

# ------------------------------------------------------------------ cards (css lifted from the generator)
def gen_css():
    t = (BC / "index.html").read_text(encoding="utf8")
    a = t.index('/* ===================== CARD (1 CSS px'); b = t.index('/* header nav + tool tabs */')
    c = t.index('/* ---------- ID CARD. 1 CSS px'); d = t.index('@media (max-width:900px)')
    return t[a:b], t[c:d]

BLEED_PX = 3 / (0.254)   # 3 mm in generator px (1 px = 0.01 in = 0.254 mm) = 11.811
def card_css_over():
    b = BLEED_PX
    return (f".card.bleed{{width:{350+2*b:.3f}px;height:{200+2*b:.3f}px}}.card.bleed .safe{{inset:{b:.3f}px}}"
            f".idc.bleed{{width:{212.5+2*b:.3f}px;height:{337.5+2*b:.3f}px}}.idc.bleed .idc-safe{{inset:{b:.3f}px}}"
            ".card.back .center .svc{display:block}")

VCARD = "BEGIN:VCARD\r\nVERSION:3.0\r\nN:;;;;\r\nFN:TechNext Pte. Ltd.\r\nORG:TechNext Pte. Ltd.\r\nEMAIL;TYPE=WORK:hello@technext.asia\r\nURL:https://technext.asia\r\nEND:VCARD"
TAGLINE = "Odoo ERP Solution and AI Automation"   # as in the business-cards generator
SERVICES = "IoT &middot; Apps &middot; Networks"
COMPANY = "TechNext Pte. Ltd."

ICONS = {
 "phone": '<svg viewBox="0 0 24 24"><path fill="#3167CA" d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z"/></svg>',
 "mail": '<svg viewBox="0 0 24 24"><path fill="#3167CA" d="M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zm8 7.2L20 6H4zm0 2.4L4 8.4V18h16V8.4z"/></svg>',
 "web": '<svg viewBox="0 0 24 24"><path fill="#3167CA" d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm6.9 6h-2.95a15.7 15.7 0 0 0-1.38-3.56A8 8 0 0 1 18.9 8zM12 4.04A14 14 0 0 1 13.91 8h-3.82A14 14 0 0 1 12 4.04zM4.26 14a8.2 8.2 0 0 1 0-4h3.38a16.5 16.5 0 0 0 0 4zm.82 2h2.95a15.7 15.7 0 0 0 1.38 3.56A8 8 0 0 1 5.08 16zM8.03 8H5.08a8 8 0 0 1 4.33-3.56A15.7 15.7 0 0 0 8.03 8zM12 19.96A14 14 0 0 1 10.09 16h3.82A14 14 0 0 1 12 19.96zM14.34 14H9.66a14.7 14.7 0 0 1 0-4h4.68a14.7 14.7 0 0 1 0 4zm.25 5.56A15.7 15.7 0 0 0 15.97 16h2.95a8 8 0 0 1-4.33 3.56zM16.36 14a16.5 16.5 0 0 0 0-4h3.38a8.2 8.2 0 0 1 0 4z"/></svg>',
}

def bc_front(bleed):
    cls = "card front" + (" bleed" if bleed else "")
    n, d = qr_path(VCARD, "m")
    qr = f'<svg viewBox="0 0 {n} {n}" shape-rendering="crispEdges"><path fill="#1F1F3D" d="{d}"/></svg>'
    rows = (f'<div class="row"><span class="ic">{ICONS["phone"]}</span>+63 900 000 0000</div>'
            f'<div class="row"><span class="ic">{ICONS["mail"]}</span>email@technext.asia</div>'
            f'<div class="row"><span class="ic">{ICONS["web"]}</span>technext.asia</div>')
    return (f'<div class="{cls}"><div class="safe"><div class="grid"></div>'
        '<svg class="bg" viewBox="0 0 350 200" aria-hidden="true"><line x1="146" y1="58" x2="240" y2="58" stroke="#3167CA" stroke-opacity=".18" stroke-width=".5"/><g fill="#3167CA" fill-opacity=".08"><rect x="150" y="44" width="7" height="14" rx="1"/><rect x="163" y="38" width="7" height="20" rx="1"/><rect x="176" y="41" width="7" height="17" rx="1"/><rect x="189" y="32" width="7" height="26" rx="1"/><rect x="202" y="35" width="7" height="23" rx="1"/><rect x="215" y="26" width="7" height="32" rx="1"/><rect x="228" y="20" width="7" height="38" rx="1"/></g><polyline points="153.5,39 166.5,33 179.5,36 192.5,27 205.5,30 218.5,21 231.5,15" fill="none" stroke="#3167CA" stroke-opacity=".3" stroke-width=".8" stroke-linejoin="round" stroke-linecap="round"/><g fill="#3167CA" fill-opacity=".4"><circle cx="153.5" cy="39" r="1.3"/><circle cx="179.5" cy="36" r="1.3"/><circle cx="205.5" cy="30" r="1.3"/><circle cx="231.5" cy="15" r="1.3"/></g></svg>'
        f'<div class="band"><div class="qrbox">{qr}</div><span class="cap">Scan to save</span></div>'
        f'<div class="main"><img class="logo" src="{uri("logo-h.svg")}" alt="">'
        f'<div class="who"><p class="name">Name Surname</p><div class="role">Position</div><div class="co">{COMPANY}</div></div>'
        f'<div class="rule"></div><div class="contacts">{rows}</div></div></div></div>')

def bc_back(bleed):
    cls = "card back" + (" bleed" if bleed else "")
    return (f'<div class="{cls}"><div class="safe"><div class="grid"></div>'
        '<svg class="bg" viewBox="0 0 350 200" aria-hidden="true"><defs><linearGradient id="barea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".09"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient></defs><path d="M-20 186 C 20 180, 45 168, 75 169 S 135 152, 170 152 S 235 131, 268 131 S 330 110, 370 102 L370 225 L-20 225Z" fill="url(#barea)"/><path d="M-20 186 C 20 180, 45 168, 75 169 S 135 152, 170 152 S 235 131, 268 131 S 330 110, 370 102" fill="none" stroke="#fff" stroke-opacity=".2" stroke-width=".8" stroke-linecap="round"/><g fill="#fff" fill-opacity=".5"><circle cx="75" cy="169" r="1.5"/><circle cx="170" cy="152" r="1.5"/><circle cx="268" cy="131" r="1.5"/></g><g stroke="#fff" stroke-opacity=".12" stroke-width=".5" stroke-dasharray="1.5 2"><line x1="75" y1="169" x2="75" y2="222"/><line x1="268" y1="131" x2="268" y2="222"/></g></svg>'
        f'<div class="center"><img class="logo" src="{uri("logo-h-white.svg")}" alt=""><div class="line"></div><div class="tag">{TAGLINE}</div><div class="svc">{SERVICES}</div></div>'
        '<div class="url">technext.asia</div></div></div>')

# Code 128-B barcode (own encoder, so no CDN needed)
C128 = ("212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 113222 123122 123221 "
        "223211 221132 221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 212123 212321 232121 111323 131123 131321 "
        "112313 132113 132311 211313 231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 231131 213113 213311 213131 "
        "311123 311321 331121 312113 312311 332111 314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 112412 122114 "
        "122411 142112 142211 241211 221114 413111 241112 134111 111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 "
        "214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 114131 311141 411131 211412 211214 211232 2331112").split()
assert len(C128) == 107 and all(sum(map(int, p)) == 11 for p in C128[:106]) and sum(map(int, C128[106])) == 13

def code128_svg(text, color=INK):
    vals = [104] + [ord(c) - 32 for c in text]
    chk = (104 + sum(v * (i + 1) for i, v in enumerate(vals[1:]))) % 103
    vals += [chk, 106]
    x, rects = 0, []
    for v in vals:
        for i, w in enumerate(C128[v]):
            w = int(w)
            if i % 2 == 0: rects.append(f"M{x} 0h{w}v40h-{w}z")
            x += w
    return f'<svg viewBox="0 0 {x} 40" preserveAspectRatio="none" style="display:block;width:150px;height:19px;margin:0 auto"><path fill="{color}" d="{"".join(rects)}"/></svg>'

def id_front(bleed, slot=False):
    cls = "idc front" + (" bleed" if bleed else "")
    return (f'<div class="{cls}"><div class="idc-safe"><div class="idc-grid"></div><div class="idc-hd"></div>'
        + ('<div class="idc-slot"></div>' if slot else '')
        + f'<img class="idc-logo" src="{uri("logo-h-white.svg")}" alt="">'
        '<div class="idc-ph" style="background:#EAF0FB;display:flex;align-items:center;justify-content:center"><span style="font-size:6px;font-weight:700;letter-spacing:.24em;color:#6FA0F5">PHOTO</span></div>'
        '<div class="idc-who"><p class="idc-name">Full Name</p><div class="idc-role">Position</div><div class="idc-dept">Department &middot; Office</div></div>'
        '<div class="idc-ft"><div><small>ID no.</small><b>TN-0000</b></div><div><small>Valid to</small><b>MM / YYYY</b></div></div>'
        '</div></div>')

def id_back(bleed, slot=False):
    cls = "idc back" + (" bleed" if bleed else "")
    def fld(l, v, w=False):
        return f'<div{" class=w" if w else ""}><small>{l}</small><b>{v}</b></div>'
    rows = (fld("ID number", "TN-0000") + fld("Department", "Department") + fld("Date issued", "DD Mon YYYY") + fld("Valid until", "DD Mon YYYY")
            + fld("Office", "Office", True) + fld("In case of emergency", "Name &middot; phone", True))
    return (f'<div class="{cls}"><div class="idc-safe"><div class="idc-grid"></div>'
        + ('<div class="idc-slot"></div>' if slot else '')
        + f'<img class="idc-blogo" src="{uri("logo-h.svg")}" alt=""><div class="idc-bt">Staff identification</div>'
        f'<div class="idc-bm"><div class="idc-fl">{rows}</div>'
        f'<div class="idc-bc">{code128_svg("TN-0000")}<span>TN-0000</span></div>'
        '<div class="idc-sig"><i></i><small>Authorised signature</small></div>'
        f'<div class="idc-note">This card is the property of <b>{COMPANY}</b> and must be shown on request. If found, please return it to 261 Waterloo Street #03-36, Singapore 180261 or email hello@technext.asia.</div></div>'
        f'<div class="idc-bf"><b>technext.asia</b><small>{TAGLINE}</small><small class="idc-svc">{SERVICES}</small></div></div></div>')

def scaled(inner_fn, tw, th, bleed, kind):
    """wrap generator-px design (1px=0.01in) into a mm box, scaled to mm exactly, clipped to the box"""
    b = 3.0 if bleed else 0.0
    bw, bh = tw + 2 * b, th + 2 * b
    if kind == "card":
        dw = (350 + 2 * BLEED_PX * (1 if bleed else 0))
    else:
        dw = (212.5 + 2 * BLEED_PX * (1 if bleed else 0))
    k = (bw / (dw * MM_PER_PX * 1.0)) * (0.96 if False else 1)  # css-px scale so design width == box width
    # 1 design px = 0.254 mm = 0.96 css px; stretch width exactly to the box width
    s = (bw / 0.2645833333) / dw   # css px per design px so that design width == box width
    return (f'<div style="width:{bw}mm;height:{bh}mm;overflow:hidden;position:relative">'
            f'<div style="position:absolute;left:0;top:0;transform:scale({s:.6f});transform-origin:0 0">{inner_fn(bleed)}</div></div>')

def build_cards():
    css_bc, css_id = gen_css()
    css = css_bc + css_id + card_css_over()
    # business card 88.9 x 50.8 mm (3.5 x 2 in)
    arts = [lambda b: scaled(lambda bb: bc_front(bb > 0), 88.9, 50.8, b > 0, "card"),
            lambda b: scaled(lambda bb: bc_back(bb > 0), 88.9, 50.8, b > 0, "card")]
    p, bl = build_print("01-bc", arts, 88.9, 50.8, css)
    shutil.copyfile(p, FILES / "01-technext-business-card-front-back-print.pdf")
    expect(FILES / "01-technext-business-card-front-back-print.pdf", 88.9 + 18, 50.8 + 18, 2)
    pdf_png(bl, FILES / "01-technext-business-card-front-300dpi.png", 300, 0)
    pdf_png(bl, FILES / "01-technext-business-card-back-300dpi.png", 300, 1)
    # previews (trim only, 200 dpi)
    for i, n in enumerate(("front", "back")):
        pdf_png(bl, IMG / f"business-card-{n}.png", 220, i, clip_mm=(3, 3, 3 + 88.9, 3 + 50.8))
    # ID card 54 x 85.6 mm
    arts = [lambda b: scaled(lambda bb: id_front(bb > 0), 54, 85.6, b > 0, "id"),
            lambda b: scaled(lambda bb: id_back(bb > 0), 54, 85.6, b > 0, "id")]
    p, bl = build_print("02-id", arts, 54, 85.6, css)
    shutil.copyfile(p, FILES / "02-technext-id-card-front-back-print.pdf")
    expect(FILES / "02-technext-id-card-front-back-print.pdf", 54 + 18, 85.6 + 18, 2)
    pdf_png(bl, FILES / "02-technext-id-card-front-300dpi.png", 300, 0)
    pdf_png(bl, FILES / "02-technext-id-card-back-300dpi.png", 300, 1)
    # preview with lanyard-slot guide (preview only, never in print files)
    arts = [lambda b: scaled(lambda bb: id_front(bb > 0, True), 54, 85.6, b > 0, "id"),
            lambda b: scaled(lambda bb: id_back(bb > 0, True), 54, 85.6, b > 0, "id")]
    _, blp = build_print("02-id-slot", arts, 54, 85.6, css)
    for i, n in enumerate(("front", "back")):
        pdf_png(blp, IMG / f"id-card-{n}.png", 300, i, clip_mm=(3, 3, 3 + 54, 3 + 85.6))
    save_expect()

# ------------------------------------------------------------------ lanyard
LAN_LEN, LAN_W, UNIT = 900.0, 20.0, 90.0
def lanyard_art(colour):
    def art(b):
        W, H = LAN_LEN + 2 * b, LAN_W + 2 * b
        if colour == "blue":
            bg, logo, plane, txt = BLUE, "logo-h-white.svg", "plane-white.svg", "#fff"
        else:
            bg, logo, plane, txt = "#fff", "logo-h-blue-solid.svg", "plane-blue-solid.svg", BLUE
        units = ""
        dot = lambda: f'<i style="display:block;width:1.7mm;height:1.7mm;border-radius:50%;background:{txt};opacity:.7"></i>'
        for i in range(10):
            units += (f'<div style="position:absolute;left:{b + i*UNIT}mm;top:{b}mm;width:{UNIT}mm;height:{LAN_W}mm;display:flex;align-items:center;justify-content:center;gap:4.5mm">'
                      f'{inline_svg(logo, "37.7mm", "5.2mm")}{dot()}'
                      f'<span style="font-family:var(--font-display);font-weight:800;font-size:4.1mm;letter-spacing:.02em;color:{txt};line-height:1;white-space:nowrap;margin-top:-.1mm">technext.asia</span>'
                      f'{dot()}</div>')
        return f'<div style="position:absolute;left:0;top:0;width:{W}mm;height:{H}mm;background:{bg}">{units}</div>'
    return art

def build_lanyard():
    for colour, n in (("blue", "03"), ("white", "03")):
        tag = f"lanyard-{colour}"
        art = lanyard_art(colour)
        p, bl = build_print(tag, [art], LAN_LEN, LAN_W)
        name = f"{n}-technext-lanyard-{colour}-900x20-print"
        shutil.copyfile(p, FILES / f"{name}.pdf"); expect(FILES / f"{name}.pdf", LAN_LEN + 18, LAN_W + 18, 1)
        # flat 1:1 artwork (trim size, no bleed)
        flat = art_pdf(art(0), LAN_LEN, LAN_W, tag + "-flat")
        fn = f"{n}-technext-lanyard-{colour}-900x20-flat-1to1"
        shutil.copyfile(flat, FILES / f"{fn}.pdf"); expect(FILES / f"{fn}.pdf", LAN_LEN, LAN_W, 1)
        pdf_png(bl, FILES / f"{fn.replace('flat-1to1','300dpi-bleed')}.png", 300, 0)
        pdf_svg(flat, FILES / f"{fn}.svg", 0, (LAN_LEN, LAN_W))
        pdf_png(flat, WORK / f"lanyard-{colour}-flat.png", 200, 0)
    build_lanyard_mock()
    save_expect()

def build_lanyard_mock():
    """flat-lay worn lanyard mock-up (drawn, no person)"""
    ppm = 1.35  # css px per mm in the mock-up (strap images are made at 3x for a crisp raster)
    strips = {}
    for colour in ("blue", "white"):
        im = Image.open(WORK / f"lanyard-{colour}-flat.png").convert("RGB")
        im = im.resize((round(LAN_LEN * ppm * 3), round(LAN_W * ppm * 3)), Image.LANCZOS).rotate(90, expand=True)
        p = WORK / f"lanyard-{colour}-vert.png"; im.save(p); strips[colour] = p.resolve().as_uri()
    idf = (IMG / "id-card-front.png").resolve().as_uri()
    def scene(colour, x0):
        sw = LAN_W * ppm
        L = 330
        # straps from shoulders (x0+/-120,40) converge at clip (x0, 40+ L*cos)
        return f'''
<div style="position:absolute;left:{x0-125}px;top:34px;width:{sw}px;height:{L}px;transform-origin:50% 0;transform:rotate(-{math.degrees(math.atan(125/ (L-6))):.2f}deg);background:url({strips[colour]}) 0 0/{sw}px auto repeat-y;box-shadow:0 2px 6px rgba(31,31,61,.25)"></div>
<div style="position:absolute;left:{x0+125-sw}px;top:34px;width:{sw}px;height:{L}px;transform-origin:50% 0;transform:rotate({math.degrees(math.atan(125/ (L-6))):.2f}deg);background:url({strips[colour]}) 0 {-LAN_LEN*ppm*0.5}px/{sw}px auto repeat-y;box-shadow:0 2px 6px rgba(31,31,61,.25)"></div>
<div style="position:absolute;left:{x0-14}px;top:{34+L-18}px;width:28px;height:40px;border-radius:5px 5px 9px 9px;background:linear-gradient(180deg,#e9edf5,#b7c0d1);box-shadow:0 2px 4px rgba(31,31,61,.3)"></div>
<div style="position:absolute;left:{x0-3}px;top:{34+L+14}px;width:6px;height:16px;border-radius:3px;background:#9aa4b8"></div>
<img src="{idf}" style="position:absolute;left:{x0-36.5}px;top:{34+L+24}px;width:73px;height:auto;box-shadow:0 8px 16px -6px rgba(31,31,61,.5);border-radius:3px">'''
    shirt = lambda x0, fill: (f'<svg style="position:absolute;left:{x0-210}px;top:0" width="420" height="560" viewBox="0 0 420 560">'
        f'<path d="M120 12 C150 52 270 52 300 12 L398 52 L412 150 L346 168 L346 560 L74 560 L74 168 L8 150 L22 52 Z" fill="{fill}" stroke="#CBD3E3" stroke-width="2"/>'
        f'<path d="M120 12 C150 52 270 52 300 12" fill="none" stroke="#B8C3D9" stroke-width="7"/></svg>')
    css = "body{background:#EAF0FB}"
    pages = [f'<div style="position:absolute;inset:0;background:#EAF0FB">'
             f'{shirt(240, "#F6F8FC")}{scene("blue", 240)}{shirt(690, "#F6F8FC")}{scene("white", 690)}'
             f'<div style="position:absolute;left:0;width:480px;top:520px;text-align:center;font:600 14px var(--font-display);color:#1E4691">Blue colourway</div>'
             f'<div style="position:absolute;left:450px;width:480px;top:520px;text-align:center;font:600 14px var(--font-display);color:#1E4691">White colourway</div></div>']
    W_mm, H_mm = 930 * MM_PER_PX, 552 * MM_PER_PX
    pdf = WORK / "lanyard-mock.pdf"
    chrome_pdf(doc(pages, round(W_mm, 3), round(H_mm, 3), css), pdf, "lanyard-mock")
    pdf_png(pdf, IMG / "lanyard-mockup.png", 192, 0)

# ------------------------------------------------------------------ garments (blazer + t-shirt)
LOGO_AR = 176 / 1275      # logo-h height / width
PLANE_AR = 176 / 210

def svg_inner(name, fill):
    t = (SRC / name).read_text(encoding="utf8")
    inner = re.search(r"<svg[^>]*>(.*)</svg>", t, re.S).group(1)
    return re.sub(r'fill="(?!none)[^"]*"', f'fill="{fill}"', inner)

def logo_g(x, y, w, fill, kind="logo"):
    """logo placed with top-left (x,y), width w (mm units), single colour"""
    if kind == "logo":
        return f'<g transform="translate({x},{y}) scale({w/1275:.6f})">{svg_inner("logo-h-white.svg", fill)}</g>'
    return f'<g transform="translate({x},{y}) scale({w/210:.6f})">{svg_inner("plane-white.svg", fill)}</g>'

def thinnest_mm(svgname, width_mm):
    """rough min-feature check: share of the artwork area that disappears when opened with discs of growing size"""
    import numpy as np, cv2
    t = (SRC / svgname).read_text(encoding="utf8")
    d = fitz.open(stream=t.encode(), filetype="svg")
    ppm = 40.0
    scale = width_mm * ppm / d[0].rect.width
    pix = d[0].get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=True)
    a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 4)[:, :, 3] > 127
    area = a.sum(); res = {}
    for dia in (0.6, 0.8, 1.0, 1.2, 1.5):
        r = max(1, int(round(dia * ppm / 2)))
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
        o = cv2.morphologyEx(a.astype(np.uint8), cv2.MORPH_OPEN, k)
        res[dia] = round(100 * (1 - o.sum() / area), 2)
    return res

TEE = {"white": ("#FFFFFF", "#B9C3D8", "#DCE2EE", "#F0F3F9", BLUE),
       "blue": (BLUE, DEEP, "#2B5EB7", "#2A5DB8", "#FFFFFF"),
       "black": ("#1A1A22", "#000000", "#34343F", "#111118", "#FFFFFF")}

def tee_body(colour, view):
    fill, stroke, seam, shade, ink = TEE[colour]
    gid = f"tg{colour}{view}"
    if view == "front":
        neck = "C290,115 330,140 380,140 C430,140 470,115 475,40"
        neck_rev = "C470,115 430,140 380,140 C330,140 290,115 285,40"
    else:
        neck = "Q380,66 475,40"
        neck_rev = "Q380,66 285,40"
    outline = "M285,40 L150,90 L24,247 L115,289 L130,232 L130,720 L630,720 L630,232 L645,289 L736,247 L610,90 L475,40 " + neck_rev + " Z"
    neck_d = f"M285,40 {neck}"
    return (f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{fill}"/><stop offset="1" stop-color="{shade}"/></linearGradient></defs>'
            f'<path d="{outline}" fill="url(#{gid})" stroke="{stroke}" stroke-width="3" stroke-linejoin="round"/>'
            f'<path d="M150,90 C172,160 150,205 130,232 M610,90 C588,160 610,205 630,232" fill="none" stroke="{seam}" stroke-width="2.4"/>'
            f'<path d="M130,700 L630,700" stroke="{seam}" stroke-width="2.4" stroke-dasharray="7 5" fill="none"/>'
            f'<path d="M34,236 L123,278 M726,236 L637,278" stroke="{seam}" stroke-width="2.4" stroke-dasharray="7 5" fill="none"/>'
            f'<path d="{neck_d}" fill="none" stroke="{seam}" stroke-width="15" stroke-linecap="round"/>'
            f'<path d="{neck_d}" fill="none" stroke="{stroke}" stroke-width="2"/>')

def tee_svg(colour, view, with_art=True, w="100%", extra=""):
    ink = TEE[colour][4]
    art = ""
    if with_art:
        if view == "front":
            art = logo_g(485 - 45, 140, 90, ink)
        else:
            art = (logo_g(380 - 130, 130, 260, ink, "plane") +
                   f'<text x="380" y="{130+260*PLANE_AR+18+22:.1f}" text-anchor="middle" font-family="Plus Jakarta Sans" font-weight="800" font-size="27" letter-spacing=".3" fill="{ink}">technext.asia</text>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 760" style="width:{w};display:block">{tee_body(colour, view)}{art}{extra}</svg>'

BLZ_L = ('<path d="M255,112 C200,180 140,480 108,728 L213,748 C225,600 235,430 250,330 C232,280 232,200 255,112 Z" fill="#14141b" stroke="#3a3a48" stroke-width="3" stroke-linejoin="round"/>'
         '<path d="M112,688 L219,710" stroke="#2c2c38" stroke-width="2.5" fill="none"/>'
         '<circle cx="136" cy="697" r="5" fill="#2c2c38"/><circle cx="156" cy="701" r="5" fill="#2c2c38"/><circle cx="176" cy="705" r="5" fill="#2c2c38"/>'
         '<path d="M500,60 L415,60 L255,112 C232,200 232,280 250,330 L256,788 Q300,808 346,803 L500,806 Z" fill="#101016" stroke="#3a3a48" stroke-width="3" stroke-linejoin="round"/>'
         '<path d="M460,64 L500,64 L500,470 Z" fill="#06060a"/>'
         '<path d="M421,62 L340,170 L384,196 L366,226 L478,440 L500,472 L452,66 Z" fill="#1d1d27" stroke="#464656" stroke-width="3" stroke-linejoin="round"/>'
         '<path d="M421,62 C440,40 500,38 500,38 L500,64 L452,66 Z" fill="#171720" stroke="#464656" stroke-width="3" stroke-linejoin="round"/>'
         '<path d="M500,472 Q500,560 446,806" fill="none" stroke="#464656" stroke-width="3"/>'
         '<path d="M284,640 L392,636 L394,668 L286,672 Z" fill="#14141b" stroke="#464656" stroke-width="3" stroke-linejoin="round"/>'
         '<path d="M256,500 C262,600 258,700 256,788" fill="none" stroke="#23232e" stroke-width="2.5"/>')

def blazer_svg(with_logo=True, w="100%", extra="", logo_w=75):
    logo = logo_g(690 - logo_w / 2, 225, logo_w, "#FFFFFF") if with_logo else ""
    cuff = ""
    if with_logo:
        cuff = f'<g transform="translate(150,610) rotate(-7)">{logo_g(0, 0, 20, "#FFFFFF", "plane")}</g>'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 850" style="width:{w};display:block">'
            f'<g>{BLZ_L}</g><g transform="translate(1000,0) scale(-1,1)">{BLZ_L}</g>'
            '<path d="M420,56 C440,34 560,34 580,56" fill="none" stroke="#464656" stroke-width="3"/>'
            '<path d="M610,360 L690,358 L692,372 L612,374 Z" fill="#0a0a0f" stroke="#464656" stroke-width="3" stroke-linejoin="round"/>'
            '<circle cx="500" cy="520" r="12" fill="#23232e" stroke="#464656" stroke-width="2"/>'
            '<circle cx="500" cy="618" r="12" fill="#23232e" stroke="#464656" stroke-width="2"/>'
            f'{logo}{cuff}{extra}</svg>')

PINK = "#E0457B"
def dim_h(x1, x2, y, label, col=PINK, fs=20, above=True):
    ty = y - 10 if above else y + fs + 8
    return (f'<g stroke="{col}" stroke-width="2" fill="none"><path d="M{x1},{y} L{x2},{y}"/><path d="M{x1},{y-8} v16 M{x2},{y-8} v16"/></g>'
            f'<text x="{(x1+x2)/2}" y="{ty}" text-anchor="middle" font-family="Inter" font-weight="600" font-size="{fs}" fill="{col}" style="paint-order:stroke;stroke:#fff;stroke-width:7px;stroke-linejoin:round">{label}</text>')

def dim_v(x, y1, y2, label, col=PINK, fs=20, left=True):
    tx = x - 12 if left else x + 12
    anc = "end" if left else "start"
    return (f'<g stroke="{col}" stroke-width="2" fill="none"><path d="M{x},{y1} L{x},{y2}"/><path d="M{x-8},{y1} h16 M{x-8},{y2} h16"/></g>'
            f'<text x="{tx}" y="{(y1+y2)/2+fs/3}" text-anchor="{anc}" font-family="Inter" font-weight="600" font-size="{fs}" fill="{col}" style="paint-order:stroke;stroke:#fff;stroke-width:7px;stroke-linejoin:round">{label}</text>')

def cl(x, y1, y2):
    return f'<path d="M{x},{y1} L{x},{y2}" stroke="#8A93AB" stroke-width="1.6" stroke-dasharray="9 6"/>'

def garment_doc(html, w_mm, h_mm, tag):
    pdf = WORK / f"{tag}.pdf"
    chrome_pdf(doc([html], round(w_mm, 3), round(h_mm, 3), "body{background:#fff}", "#fff"), pdf, tag)
    return pdf

def trim_pdf(pdf, w_mm, h_mm, off_mm=1.0):
    """Chrome rounds page sizes to whole pixels; render on a 1 mm larger page, then set MediaBox/CropBox to the exact size"""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import RectangleObject
    rd = PdfReader(str(pdf))
    pg = rd.pages[0]
    H = float(pg.mediabox.height)
    pt = lambda v: v / 25.4 * 72
    box = RectangleObject([pt(off_mm), H - pt(off_mm + h_mm), pt(off_mm + w_mm), H - pt(off_mm)])
    pg.mediabox = box; pg.cropbox = box; pg.trimbox = box; pg.artbox = box; pg.bleedbox = box
    wr = PdfWriter(); wr.add_page(pg)
    out = str(pdf) + ".tmp"
    with open(out, "wb") as f: wr.write(f)
    os.replace(out, str(pdf))

def art_pdf(inner_html, w_mm, h_mm, tag):
    """exact-size artwork PDF (no bleed, no marks), pure vector"""
    pdf = WORK / f"{tag}.pdf"
    page = f'<div style="position:absolute;left:1mm;top:1mm;width:{w_mm}mm;height:{h_mm}mm">{inner_html}</div>'
    chrome_pdf(doc([page], round(w_mm + 2, 3), round(h_mm + 2, 3)), pdf, tag)
    trim_pdf(pdf, w_mm, h_mm)
    return pdf

def solid_logo_svg_file(path, fill, w_mm, kind="logo"):
    h = w_mm * (LOGO_AR if kind == "logo" else PLANE_AR)
    vb = "0 0 1275 176" if kind == "logo" else "0 0 210 176"
    inner = svg_inner("logo-h-white.svg" if kind == "logo" else "plane-white.svg", fill)
    Path(path).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w_mm}mm" height="{h:.3f}mm" viewBox="{vb}">{inner}</svg>', encoding="utf8")

def build_blazer():
    n = "04"
    stats = {}
    for wmm in (75, 90):
        h = wmm * LOGO_AR
        solid_logo_svg_file(FILES / f"{n}-technext-blazer-logo-{wmm}mm-white-thread.svg", "#FFFFFF", wmm)
        # pdf: black linework version (thread colour is white; shown black so it is visible on the page)
        inner = f'<svg viewBox="0 0 1275 176" style="width:{wmm}mm;height:{h:.3f}mm;display:block">{svg_inner("logo-h-white.svg", "#000000")}</svg>'
        pdf = art_pdf(inner, wmm, round(h, 3), f"blazer-logo-{wmm}")
        nm = f"{n}-technext-blazer-logo-{wmm}mm-vector.pdf"
        shutil.copyfile(pdf, FILES / nm); expect(FILES / nm, wmm, round(h, 3), 1)
        stats[wmm] = thinnest_mm("logo-h-white.svg", wmm)
    solid_logo_svg_file(FILES / f"{n}-technext-blazer-plane-mark-20mm-white-thread.svg", "#FFFFFF", 20, "plane")
    ph = 20 * PLANE_AR
    inner = f'<svg viewBox="0 0 210 176" style="width:20mm;height:{ph:.3f}mm;display:block">{svg_inner("plane-white.svg", "#000000")}</svg>'
    pdf = art_pdf(inner, 20, round(ph, 3), "blazer-plane")
    nm = f"{n}-technext-blazer-plane-mark-20mm-vector.pdf"
    shutil.copyfile(pdf, FILES / nm); expect(FILES / nm, 20, round(ph, 3), 1)
    stats["plane20"] = thinnest_mm("plane-white.svg", 20)
    (OUT / "stats-blazer.json").write_text(json.dumps(stats))
    # mock-up on a light wash (drawn, no photo, no person)
    html = f'<div style="position:absolute;inset:0;background:#EAF0FB"><div style="position:absolute;left:12mm;top:6mm;width:176mm">{blazer_svg()}</div></div>'
    pdf = garment_doc(html, 200, 160, "blazer-mock")
    pdf_png(pdf, IMG / "blazer-mockup.png", 170, 0)
    shutil.copyfile(IMG / "blazer-mockup.png", FILES / f"{n}-technext-blazer-mockup.png")
    # placement diagram (A4 landscape)
    lh = 75 * LOGO_AR
    dg = (dim_v(150, 60, 225, "165 mm", left=True) + cl(500, 20, 830) +
          dim_h(500, 690, 190, "190 mm to logo centre") +
          f'<rect x="{690-45}" y="225" width="90" height="{90*LOGO_AR:.2f}" fill="none" stroke="{PINK}" stroke-width="1.6" stroke-dasharray="6 4"/>' +
          dim_h(652.5, 727.5, 262, "75 mm", above=False) +
          dim_h(645, 735, 300, "alt 90 mm", above=False) +
          f'<path d="M150,60 L590,60" stroke="{PINK}" stroke-width="2" stroke-dasharray="3 5"/>' +
          dim_v(86, 745, 628, "60 mm", left=True) +
          dim_h(138, 158, 586, "20 mm", above=True))
    sheet = (f'<div style="position:absolute;inset:0;background:#fff;font-family:Inter">'
             f'<div style="position:absolute;left:12mm;top:10mm;font:800 15pt var(--font-display);color:{INK}">TechNext black blazer - embroidery placement (front)</div>'
             f'<div style="position:absolute;left:12mm;top:19mm;font-size:8.5pt;color:#4C4C63">Left chest logo 75 mm wide (alt 90 mm), white thread, size M flat lay, 1 unit = 1 mm. Indicative: supplier to confirm on the actual garment.</div>'
             f'<div style="position:absolute;left:10mm;top:26mm;width:170mm">{blazer_svg(w="100%", extra=dg)}</div>'
             f'<div style="position:absolute;left:186mm;top:30mm;width:100mm;font-size:8.5pt;line-height:1.5;color:{INK}">'
             f'<b style="font-family:var(--font-display)">Main logo (left chest)</b><br>Width 75 mm (alt 90 mm), height {lh:.1f} mm.<br>Top edge 165 mm below the shoulder-neck point (HPS).<br>Centre 190 mm from centre front, on the chest panel beside the lapel. Keep 15 mm clear of lapel edge and armhole seam.<br><br>'
             f'<b style="font-family:var(--font-display)">Optional plane mark</b><br>20 mm wide, right cuff outer sleeve, bottom edge 60 mm above the cuff hem. Alternative: centred on the back neck, 20 mm below the collar seam.<br><br>'
             f'<b style="font-family:var(--font-display)">Thread</b><br>White on black. Embroiderer to match the nearest thread to white. Logo artwork is flat single colour, no gradients.</div></div>')
    pdf = garment_doc(sheet, 297, 210, "blazer-place")
    nm = f"{n}-technext-blazer-placement-diagram.pdf"
    shutil.copyfile(pdf, FILES / nm); expect(FILES / nm, 297, 210, 1)
    pdf_png(pdf, IMG / "blazer-placement.png", 130, 0)
    save_expect()

def build_tshirt():
    n = "05"
    bh = 260 * PLANE_AR
    for colour, fill in (("blue", BLUE), ("white", "#FFFFFF")):
        h = 90 * LOGO_AR
        solid_logo_svg_file(FILES / f"{n}-technext-tshirt-chest-logo-90mm-{colour}-print.svg", fill, 90)
        inner = f'<svg viewBox="0 0 1275 176" style="width:90mm;height:{h:.3f}mm;display:block">{svg_inner("logo-h-white.svg", fill)}</svg>'
        pdf = art_pdf(inner, 90, round(h, 3), f"tee-chest-{colour}")
        nm = f"{n}-technext-tshirt-chest-logo-90mm-{colour}-print"
        shutil.copyfile(pdf, FILES / f"{nm}.pdf"); expect(FILES / f"{nm}.pdf", 90, round(h, 3), 1)
        pdf_png(pdf, FILES / f"{nm}-300dpi.png", 300, 0, alpha=True)
        H = round(bh + 18 + 27, 2)
        inner = (f'<svg viewBox="0 0 210 176" style="position:absolute;left:0;top:0;width:260mm;height:{bh:.3f}mm">{svg_inner("plane-white.svg", fill)}</svg>'
                 f'<div style="position:absolute;left:0;top:{bh+18:.3f}mm;width:260mm;text-align:center;font-family:var(--font-display);font-weight:800;font-size:27mm;line-height:27mm;letter-spacing:.01em;color:{fill};white-space:nowrap">technext.asia</div>')
        pdf = art_pdf(inner, 260, H, f"tee-back-{colour}")
        nm = f"{n}-technext-tshirt-back-print-260mm-{colour}"
        shutil.copyfile(pdf, FILES / f"{nm}.pdf"); expect(FILES / f"{nm}.pdf", 260, H, 1)
        pdf_png(pdf, FILES / f"{nm}-300dpi.png", 300, 0, alpha=True)
        pdf_svg(pdf, FILES / f"{nm}.svg", 0, (260, H))
    for colour in ("white", "blue"):
        html = (f'<div style="position:absolute;inset:0;background:#EAF0FB"><div style="position:absolute;left:4mm;top:2mm;width:140mm">{tee_svg(colour, "front")}</div>'
                f'<div style="position:absolute;left:152mm;top:2mm;width:140mm">{tee_svg(colour, "back")}</div></div>')
        pdf = garment_doc(html, 296, 142, f"tee-mock-{colour}")
        pdf_png(pdf, IMG / f"tshirt-mockup-{colour}.png", 150, 0)
        shutil.copyfile(IMG / f"tshirt-mockup-{colour}.png", FILES / f"{n}-technext-tshirt-mockup-{colour}-shirt.png")
    f_extra = (cl(380, 10, 740) + dim_v(560, 40, 140, "100 mm", left=False) +
               dim_h(380, 485, 236, "105 mm", above=False) + f'<path d="M485,160 v84" stroke="{PINK}" stroke-width="1.4" stroke-dasharray="3 4"/>' + dim_h(440, 530, 176, "90 mm", above=False) +
               f'<path d="M285,40 L475,40" stroke="{PINK}" stroke-width="2" stroke-dasharray="3 5"/>' +
               f'<text x="380" y="26" text-anchor="middle" font-family="Inter" font-weight="600" font-size="19" fill="{PINK}">shoulder-neck point (HPS) line</text>')
    tot = bh + 18 + 22
    b_extra = (cl(380, 10, 740) + dim_v(232, 40, 130, "90 mm", left=True) + dim_h(250, 510, 118, "260 mm", above=True) +
               dim_v(585, 130, 130 + tot, f"{tot:.0f} mm", left=False) +
               f'<path d="M285,40 L475,40" stroke="{PINK}" stroke-width="2" stroke-dasharray="3 5"/>' +
               f'<text x="380" y="26" text-anchor="middle" font-family="Inter" font-weight="600" font-size="19" fill="{PINK}">back collar seam line</text>')
    sheet = (f'<div style="position:absolute;inset:0;background:#fff">'
             f'<div style="position:absolute;left:12mm;top:9mm;font:800 15pt var(--font-display);color:{INK}">TechNext T-shirt - print placement</div>'
             f'<div style="position:absolute;left:12mm;top:18mm;font-size:8.5pt;color:#4C4C63">Front left chest 90 mm wide, back 260 mm wide. Adult size M flat lay, 1 unit = 1 mm. Indicative: confirm on the garment size run.</div>'
             f'<div style="position:absolute;left:8mm;top:22mm;width:132mm">{tee_svg("white", "front", w="100%", extra=f_extra)}</div>'
             f'<div style="position:absolute;left:152mm;top:22mm;width:132mm">{tee_svg("white", "back", w="100%", extra=b_extra)}</div>'
             f'<div style="position:absolute;left:12mm;top:152mm;width:272mm;font-size:8.5pt;line-height:1.55;color:{INK}">'
             f'<b style="font-family:var(--font-display)">Front.</b> Logo 90 mm x {90*LOGO_AR:.1f} mm, top edge 100 mm below the shoulder-neck point, centre 105 mm from centre front on the wearer\'s left. '
             f'<b style="font-family:var(--font-display)">Back.</b> Plane brandmark 260 mm x {bh:.0f} mm with technext.asia below (about 200 mm wide), top edge 90 mm below the collar seam, centred. '
             f'<b style="font-family:var(--font-display)">Colours.</b> White shirt: blue print #3167CA. Blue shirt #3167CA (or black): white print. Single flat colour per print, no gradients. Printer to match nearest Pantone/CMYK to #3167CA (white ink or underbase on dark shirts if needed).</div></div>')
    pdf = garment_doc(sheet, 297, 210, "tee-place")
    nm = f"{n}-technext-tshirt-placement-diagram.pdf"
    shutil.copyfile(pdf, FILES / nm); expect(FILES / nm, 297, 210, 1)
    pdf_png(pdf, IMG / "tshirt-placement.png", 130, 0)
    save_expect()

def cmd_garments():
    build_blazer(); build_tshirt()


# ------------------------------------------------------------------ banners
OFFICES = "Singapore HQ &middot; Taguig City &middot; Ho Chi Minh City"
SUBLINE = "BIR CAS and E-Invoicing (EIS) set-up for business owners and finance teams."
CTA = "Talk to BIR Expert Adviser"
SITE_URL = "https://technext.asia"

def U(n):
    return f"calc(var(--u)*{n:.3f})"

def grid_svg(color, op, w_u, h_u, step=6):
    """vector grid (svg pattern) filling a w_u x h_u box (units)"""
    return (f'<svg style="position:absolute;left:0;top:0;width:{U(w_u)};height:{U(h_u)}" viewBox="0 0 {w_u} {h_u}" preserveAspectRatio="none">'
            f'<defs><pattern id="gp{int(w_u)}{int(op*100)}" width="{step}" height="{step}" patternUnits="userSpaceOnUse"><path d="M{step} 0H0V{step}" fill="none" stroke="{color}" stroke-opacity="{op}" stroke-width="0.12"/></pattern></defs>'
            f'<rect width="{w_u}" height="{h_u}" fill="url(#gp{int(w_u)}{int(op*100)})"/></svg>')

def qr_card(size_u):
    return (f'<div style="width:{U(size_u)};height:{U(size_u)};background:#fff;border-radius:{U(size_u*0.07)};padding:{U(size_u*0.09)}">'
            f'{qr_svg(SITE_URL, INK, "q")}</div>')

def pill(text, fs, bg, fg, padx=None, h=None):
    padx = padx if padx is not None else fs * 1.5
    h = h if h is not None else fs * 2.5
    return (f'<div style="display:inline-flex;align-items:center;height:{U(h)};padding:0 {U(padx)};border-radius:{U(h/2)};background:{bg};color:{fg};'
            f'font-family:var(--font-display);font-weight:800;font-size:{U(fs)};white-space:nowrap">{text}</div>')

def banner_land(W, H, b):
    u = H / 100.0
    Wu = W / u
    pw = Wu * 0.25                       # right panel width (u)
    k = (Wu * 0.75) / 150.0              # left text scale (tarp = 1)
    pk = pw / 50.0
    mx = 7 * k
    qs = pw * 0.60
    left_w = Wu - pw
    logo_h = 6.4 * k
    ft = 2.25 * k
    root = (f'<div style="--u:{u:.5f}mm;position:absolute;inset:0;background:#fff;overflow:hidden">'
            # pale grid wash behind the message
            f'<div style="position:absolute;left:0;top:0;width:{U(left_w+b/u)};height:100%;background:linear-gradient(180deg,#FFFFFF 0%,{WASH} 100%)"></div>'
            f'<div style="position:absolute;left:{U(b/u)};top:{U(b/u)};width:{U(Wu)};height:{U(100)}">{grid_svg(BLUE, .07, Wu, 100, 7 if W>1000 else 6)}</div>'
            # right panel (bleeds right/top/bottom)
            f'<div style="position:absolute;left:{U(b/u+left_w)};top:0;right:0;bottom:0;background:linear-gradient(165deg,#4379DB 0%,{BLUE} 42%,{DEEP} 100%);overflow:hidden">'
            f'<div style="position:absolute;left:{U(-pw*0.55)};top:{U(6)};width:{U(pw*1.7)};opacity:.10;transform:rotate(-9deg)">{inline_svg("plane-white.svg", "100%", "auto")}</div>'
            f'</div>'
            # content box = trim area
            f'<div style="position:absolute;left:{U(b/u)};top:{U(b/u)};width:{U(Wu)};height:{U(100)}">'
            # left column
            f'<div style="position:absolute;left:{U(mx)};top:{U(6.5*k+ (1-k)*8)};width:{U(left_w-2*mx)};height:{U(100-2*(6.5*k+(1-k)*8))};display:flex;flex-direction:column;justify-content:space-between">'
            f'<div>{inline_svg("logo-h.svg", U(logo_h/LOGO_AR), U(logo_h))}</div>'
            f'<div>'
            f'<div style="font-family:var(--font-display);font-weight:800;color:{BLUE};font-size:{U(26*k)};line-height:{U(24.5*k)};letter-spacing:-.025em;white-space:nowrap">5 Days*</div>'
            f'<div style="margin-top:{U(3.6*k)};font-family:var(--font-display);font-weight:800;color:{INK};font-size:{U(11*k)};line-height:{U(12*k)};letter-spacing:-.02em;white-space:nowrap">BIR CAS Set-Up</div>'
            f'<div style="margin-top:{U(2.6*k)};max-width:{U(102*k)};font-family:var(--font-body);font-weight:500;color:{INK};font-size:{U(4.0*k)};line-height:1.4">{SUBLINE}</div>'
            f'<div style="margin-top:{U(3.4*k)}">{pill(CTA, 3.7*k, BLUE, "#fff")}</div>'
            f'</div>'
            f'<div style="border-top:{U(0.22*k)} solid {PALE};padding-top:{U(2.4*k)}">'
            f'<div style="font-family:var(--font-display);font-weight:700;color:{DEEP};font-size:{U(2.9*k)};letter-spacing:.01em">{OFFICES}</div>'
            f'<div style="margin-top:{U(1.2*k)};font-family:var(--font-body);font-weight:500;color:#4C4C63;font-size:{U(ft)};line-height:1.35">{FOOTNOTE}</div>'
            f'<div style="margin-top:{U(0.5*k)};font-family:var(--font-body);font-weight:600;color:#4C4C63;font-size:{U(ft)};line-height:1.35">{DISCLAIMER}</div>'
            f'</div></div>'
            # right panel content
            f'<div style="position:absolute;left:{U(left_w)};top:0;width:{U(pw)};height:{U(100)};display:flex;flex-direction:column;align-items:center;justify-content:center;gap:{U(3.2*pk)}">'
            f'{qr_card(qs)}'
            f'<div style="font-family:var(--font-display);font-weight:700;font-size:{U(2.5*pk)};letter-spacing:.24em;text-transform:uppercase;color:{PALE}">Scan to visit</div>'
            f'<div style="font-family:var(--font-display);font-weight:800;font-size:{U(5.4*pk)};letter-spacing:.01em;color:#fff;margin-top:{U(1*pk)}">technext.asia</div>'
            f'</div></div></div>')
    return root

def banner_port(W, H, b):
    u = W / 100.0
    Hu = H / u
    bu = b / u
    mx = 8
    root = (f'<div style="--u:{u:.5f}mm;position:absolute;inset:0;background:#fff;overflow:hidden">'
            # blue lower block (bleeds left/right/bottom)
            f'<div style="position:absolute;left:0;right:0;top:{U(bu+112)};bottom:0;background:linear-gradient(170deg,#4379DB 0%,{BLUE} 40%,{DEEP} 100%);overflow:hidden">'
            f'<div style="position:absolute;left:{U(30)};top:{U(26)};width:{U(98)};opacity:.09;transform:rotate(-9deg)">{inline_svg("plane-white.svg", "100%", "auto")}</div>'
            f'</div>'
            f'<div style="position:absolute;left:0;right:0;top:0;height:{U(bu+112)};background:linear-gradient(180deg,#FFFFFF 0%,{WASH} 100%)"></div>'
            f'<div style="position:absolute;left:{U(bu)};top:{U(bu)};width:{U(100)};height:{U(112)};overflow:visible">{grid_svg(BLUE, .07, 100, 112, 7)}</div>'
            f'<div style="position:absolute;left:{U(bu)};top:{U(bu)};width:{U(100)};height:{U(Hu)}">'
            f'<div style="position:absolute;left:{U(mx)};top:{U(8)}">{inline_svg("logo-h.svg", U(46), U(46*176/1275))}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(30)};width:{U(100-2*mx)}">'
            f'<div style="font-family:var(--font-display);font-weight:800;color:{BLUE};font-size:{U(23)};line-height:{U(22)};letter-spacing:-.025em;white-space:nowrap">5 Days*</div>'
            f'<div style="margin-top:{U(4.8)};font-family:var(--font-display);font-weight:800;color:{INK};font-size:{U(10.2)};line-height:{U(11)};letter-spacing:-.02em;white-space:nowrap">BIR CAS Set-Up</div>'
            f'<div style="margin-top:{U(5)};font-family:var(--font-body);font-weight:500;color:{INK};font-size:{U(4.7)};line-height:1.38">{SUBLINE}</div>'
            f'</div>'
            # blue block content (all above the bottom 200 mm that goes into the roll-up base)
            f'<div style="position:absolute;left:{U(mx)};top:{U(126)}">{pill(CTA, 4.4, "#fff", BLUE, 4.4, 11)}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(147)};display:flex;align-items:center;gap:{U(5)}">'
            f'{qr_card(36)}'
            f'<div><div style="font-family:var(--font-display);font-weight:700;font-size:{U(2.6)};letter-spacing:.24em;text-transform:uppercase;color:{PALE}">Scan to visit</div>'
            f'<div style="margin-top:{U(1.6)};font-family:var(--font-display);font-weight:800;font-size:{U(6.1)};color:#fff;letter-spacing:.01em">technext.asia</div></div></div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(196)};width:{U(100-2*mx)};border-top:{U(0.25)} solid rgba(255,255,255,.35);padding-top:{U(3)}">'
            f'<div style="font-family:var(--font-display);font-weight:700;color:#fff;font-size:{U(3.3)};letter-spacing:.01em">{OFFICES}</div>'
            f'<div style="margin-top:{U(1.6)};font-family:var(--font-body);font-weight:500;color:{PALE};font-size:{U(2.5)};line-height:1.4">{FOOTNOTE}</div>'
            f'<div style="margin-top:{U(.8)};font-family:var(--font-body);font-weight:600;color:{PALE};font-size:{U(2.5)};line-height:1.4">{DISCLAIMER}</div>'
            f'</div></div></div>')
    return root

BANNERS = {
    # key: (file number, name, W mm, H mm, bleed mm, builder, note)
    "rollup": ("06", "banner-rollup-80x200cm", 800.0, 2000.0, 10.0, banner_port),
    "tarp": ("07", "banner-tarpaulin-6x3ft", 1828.8, 914.4, 20.0, banner_land),
    "a3": ("08", "banner-table-top-a3", 420.0, 297.0, 3.0, banner_land),
}

def build_banners(keys=None):
    for key, (n, name, W, H, b, fn) in BANNERS.items():
        if keys and key not in keys: continue
        tag = f"{n}-{name}"
        art = (lambda bb, fn=fn, W=W, H=H: fn(W, H, bb))
        # print pdf: bleed + crop marks, full size 1:1 vector
        p, bl = build_print(tag, [art], W, H, "", bleed=b, margin=b + 10.0 if W < 1000 else b + 30.0, mk=None if W < 1000 else dict(gap=b + 3.0, ln=25.0, wd=0.5))
        mg = (b + 10.0) if W < 1000 else (b + 30.0)
        shutil.copyfile(p, FILES / f"{n}-technext-{name}-print-bleed-marks-1to1.pdf")
        expect(FILES / f"{n}-technext-{name}-print-bleed-marks-1to1.pdf", W + 2 * mg, H + 2 * mg, 1)
        # proof png of the trimmed artwork (resolution limited by size)
        dpi = {"a3": 300, "tarp": 30, "rollup": 30}[key]
        pdf_png(bl, FILES / f"{n}-technext-{name}-proof-{dpi}dpi.png", dpi, 0)
        pv = {"a3": 110, "tarp": 16, "rollup": 20}[key]
        pdf_png(bl, IMG / f"{name}.png", pv, 0, clip_mm=(b, b, b + W, b + H))
    save_expect()

def cmd_banners():
    build_banners()


# ------------------------------------------------------------------ page, check, publish
def kb(path):
    s = Path(path).stat().st_size
    return f"{s/1024/1024:.1f} MB" if s > 1024 * 1024 else f"{max(1, round(s/1024))} KB"

def dl(fn, label, kind):
    return (fn, label, kind)

ITEMS = [
 dict(id="business-card", n="01", title="Business card", lead="3.5 x 2 in (PH standard), front and back. Same design as the business-card generator, blank template version.",
  imgs=[("business-card-front.png", "Business card front", 440), ("business-card-back.png", "Business card back", 440)],
  spec=[("Size", "3.5 x 2 in (88.9 x 50.8 mm), landscape, 2 sides"), ("Bleed", "3 mm each side (print PDF page = 94.9 x 56.8 mm of artwork plus crop marks)"),
        ("Safe margin", "4 mm inside the trim line"), ("Colours", "RGB hex: blue #3167CA, deep blue #1E4691, light blue #6FA0F5, ink #1F1F3D, white. Printer to match nearest Pantone/CMYK to #3167CA."),
        ("Material / finish", "350 gsm uncoated or matt-laminated card. Optional soft-touch matt. No foil or spot UV needed."),
        ("Files", "Print PDF (2 pages), front PNG and back PNG at 300 dpi with bleed")],
  dls=[dl("01-technext-business-card-front-back-print.pdf", "Print PDF, front + back, bleed + crop marks", "PDF"),
       dl("01-technext-business-card-front-300dpi.png", "Front PNG, 300 dpi, with bleed", "PNG"),
       dl("01-technext-business-card-back-300dpi.png", "Back PNG, 300 dpi, with bleed", "PNG")],
  note='These files show a blank template (Name Surname / Position / +63 900 000 0000 / email@technext.asia). To print a real card, <a href="../business-cards/#business">personalise it in the generator</a> and send that PDF instead. The template QR saves the TechNext company contact.'),
 dict(id="id-card", n="02", title="ID card", lead="CR80 portrait, front and back, template version of the ID generator design.",
  imgs=[("id-card-front.png", "ID card front (dashed slot guide is preview only)", 250), ("id-card-back.png", "ID card back", 250)],
  spec=[("Size", "CR80 54 x 85.6 mm, portrait, 2 sides"), ("Bleed", "3 mm each side (print PDF page = 60 x 91.6 mm of artwork plus crop marks)"),
        ("Safe margin", "4 mm inside the trim line"), ("Colours", "RGB hex: blue #3167CA, deep blue #1E4691, ink #1F1F3D, wash #EAF0FB, white. Printer to match nearest Pantone/CMYK to #3167CA."),
        ("Material / finish", "PVC CR80 card, 0.76 mm, gloss or matt laminate, lanyard slot punched at the top centre (slot position per the printer's template)."),
        ("Files", "Print PDF (2 pages), front PNG and back PNG at 300 dpi with bleed")],
  dls=[dl("02-technext-id-card-front-back-print.pdf", "Print PDF, front + back, bleed + crop marks", "PDF"),
       dl("02-technext-id-card-front-300dpi.png", "Front PNG, 300 dpi, with bleed", "PNG"),
       dl("02-technext-id-card-back-300dpi.png", "Back PNG, 300 dpi, with bleed", "PNG")],
  note='The lanyard slot guide appears in the preview only and is not in any print file. The photo box, name, position, ID number and barcode are placeholders: <a href="../business-cards/#id">personalise each card in the generator</a>.'),
 dict(id="lanyard", n="03", title="ID lace (lanyard)", lead="20 mm x 900 mm sublimation strip, two colourways.",
  imgs=[("lanyard-mockup.png", "Worn lanyard mock-up, blue and white colourways", 900), ("lanyard-flat-blue.png", "Blue flat artwork, first 300 mm of 900 mm", 900), ("lanyard-flat-white.png", "White flat artwork, first 300 mm of 900 mm", 900)],
  spec=[("Size", "20 mm wide x 900 mm flat length (about 450 mm drop when joined)"), ("Bleed", "3 mm on all sides in the print PDF; flat 1:1 PDF is the exact 900 x 20 mm trim"),
        ("Safe margin", "2 mm top and bottom; pattern repeats every 90 mm, 10 repeats, join seam falls between repeats"),
        ("Colours", "Blue: background #3167CA, white logo and text. White: #FFFFFF, logo and text #3167CA. Flat colours, no gradients. Printer to match nearest Pantone/CMYK to #3167CA and send a colour proof (sublimation shifts colour)."),
        ("Material / finish", "Polyester, dye-sublimation print, 20 mm flat. Fittings (swivel hook, breakaway safety clip) per supplier."),
        ("Files", "Print PDF, flat 1:1 PDF, outlined SVG and 300 dpi PNG for each colourway")],
  dls=[dl("03-technext-lanyard-blue-900x20-print.pdf", "Blue, print PDF, bleed + crop marks", "PDF"), dl("03-technext-lanyard-blue-900x20-flat-1to1.pdf", "Blue, flat artwork PDF 1:1", "PDF"),
       dl("03-technext-lanyard-blue-900x20-flat-1to1.svg", "Blue, vector SVG (text outlined)", "SVG"), dl("03-technext-lanyard-blue-900x20-300dpi-bleed.png", "Blue, PNG 300 dpi", "PNG"),
       dl("03-technext-lanyard-white-900x20-print.pdf", "White, print PDF, bleed + crop marks", "PDF"), dl("03-technext-lanyard-white-900x20-flat-1to1.pdf", "White, flat artwork PDF 1:1", "PDF"),
       dl("03-technext-lanyard-white-900x20-flat-1to1.svg", "White, vector SVG (text outlined)", "SVG"), dl("03-technext-lanyard-white-900x20-300dpi-bleed.png", "White, PNG 300 dpi", "PNG")],
  note="The mock-up is a drawing for approval only. The logo is a flat one-colour version so colours stay exact on polyester."),
 dict(id="blazer", n="04", title="Black blazer", lead="Left chest embroidery in white thread, with an optional small plane mark.",
  imgs=[("blazer-mockup.png", "Black blazer flat mock-up", 640), ("blazer-placement.png", "Placement diagram with measurements", 900)],
  spec=[("Main logo", "Horizontal logo, white thread, left chest, 75 mm wide x 10.4 mm high (alternative 90 mm x 12.4 mm)"),
        ("Placement", "Top edge 165 mm below the shoulder-neck point, centre 190 mm from centre front, beside the lapel. Indicative for size M: supplier to confirm on the garment."),
        ("Optional mark", "Plane mark 20 mm wide, right cuff (outer sleeve, 60 mm above the hem) or centred on the back neck"),
        ("Artwork", "Solid single colour, no gradients, no outlines to digitise. Thinnest strokes of the light 'Tech' lettering measure about 1.1 mm at 75 mm and 1.3 mm at 90 mm wide; use 90 mm if the embroiderer needs more."),
        ("Colours", "White thread on black blazer. Embroiderer to match the nearest thread to white. Brand blue #3167CA is not used on the blazer."),
        ("Material / finish", "Embroidery on suiting with cutaway backing; stitch file (DST/PES) to be digitised by the embroiderer from the vector and approved on a sample."),
        ("Files", "SVG (white) and PDF (black linework) for 75 mm, 90 mm and the plane mark, mock-up PNG, placement diagram PDF")],
  dls=[dl("04-technext-blazer-logo-75mm-white-thread.svg", "Logo 75 mm, SVG (white)", "SVG"), dl("04-technext-blazer-logo-75mm-vector.pdf", "Logo 75 mm, vector PDF", "PDF"),
       dl("04-technext-blazer-logo-90mm-white-thread.svg", "Logo 90 mm, SVG (white)", "SVG"), dl("04-technext-blazer-logo-90mm-vector.pdf", "Logo 90 mm, vector PDF", "PDF"),
       dl("04-technext-blazer-plane-mark-20mm-white-thread.svg", "Plane mark 20 mm, SVG (white)", "SVG"), dl("04-technext-blazer-plane-mark-20mm-vector.pdf", "Plane mark 20 mm, vector PDF", "PDF"),
       dl("04-technext-blazer-placement-diagram.pdf", "Placement diagram, A4 PDF", "PDF"), dl("04-technext-blazer-mockup.png", "Mock-up PNG", "PNG")],
  note="The PDFs are drawn in black so they can be seen on a white page; the thread colour is white. The SVGs are white on transparent. Vector artwork is not a stitch file."),
 dict(id="tshirt", n="05", title="T-shirt", lead="Front left chest logo and a large back print, in two shirt colours.",
  imgs=[("tshirt-mockup-white.png", "White T-shirt, blue print, front and back", 760), ("tshirt-mockup-blue.png", "Blue T-shirt, white print, front and back", 760), ("tshirt-placement.png", "Placement diagram with measurements", 900)],
  spec=[("Front", "Left chest horizontal logo, 90 mm x 12.4 mm. Top edge 100 mm below the shoulder-neck point, centre 105 mm from centre front."),
        ("Back", "Plane brandmark 260 mm x 218 mm with technext.asia below (about 200 mm wide), 260 x 258 mm in all. Top edge 90 mm below the collar seam, centred."),
        ("Shirt colours", "White shirt with blue print #3167CA. Blue shirt #3167CA with white print (a black shirt also works with the white print files)."),
        ("Colours", "One flat colour per print. Printer to match nearest Pantone/CMYK to #3167CA. White ink or underbase on dark shirts if needed."),
        ("Method", "Silkscreen or DTF. Vectors are single colour with no gradients; PNGs are transparent at 300 dpi at final size."),
        ("Material", "Cotton or cotton-poly T-shirt, adult size run, placement shown for size M."),
        ("Files", "Chest logo and back art for both print colours: SVG or PDF vector plus 300 dpi transparent PNG; mock-ups; placement diagram")],
  dls=[dl("05-technext-tshirt-chest-logo-90mm-blue-print.svg", "Chest logo, blue, SVG", "SVG"), dl("05-technext-tshirt-chest-logo-90mm-blue-print.pdf", "Chest logo, blue, PDF", "PDF"), dl("05-technext-tshirt-chest-logo-90mm-blue-print-300dpi.png", "Chest logo, blue, PNG", "PNG"),
       dl("05-technext-tshirt-chest-logo-90mm-white-print.svg", "Chest logo, white, SVG", "SVG"), dl("05-technext-tshirt-chest-logo-90mm-white-print.pdf", "Chest logo, white, PDF", "PDF"), dl("05-technext-tshirt-chest-logo-90mm-white-print-300dpi.png", "Chest logo, white, PNG", "PNG"),
       dl("05-technext-tshirt-back-print-260mm-blue.svg", "Back art, blue, SVG", "SVG"), dl("05-technext-tshirt-back-print-260mm-blue.pdf", "Back art, blue, PDF", "PDF"), dl("05-technext-tshirt-back-print-260mm-blue-300dpi.png", "Back art, blue, PNG", "PNG"),
       dl("05-technext-tshirt-back-print-260mm-white.svg", "Back art, white, SVG", "SVG"), dl("05-technext-tshirt-back-print-260mm-white.pdf", "Back art, white, PDF", "PDF"), dl("05-technext-tshirt-back-print-260mm-white-300dpi.png", "Back art, white, PNG", "PNG"),
       dl("05-technext-tshirt-placement-diagram.pdf", "Placement diagram, A4 PDF", "PDF"),
       dl("05-technext-tshirt-mockup-white-shirt.png", "Mock-up, white shirt", "PNG"), dl("05-technext-tshirt-mockup-blue-shirt.png", "Mock-up, blue shirt", "PNG")],
  note="Back art is shown with the plane in the same single colour as the text so it can be screen printed in one pass."),
 dict(id="banners", n="06", title="Banners", lead="Roll-up standee, tarpaulin and table-top A3 sign, all with the 5 Days* BIR CAS Set-Up message.",
  imgs=[("banner-rollup-80x200cm.png", "Roll-up 80 x 200 cm", 250), ("banner-tarpaulin-6x3ft.png", "Tarpaulin 6 x 3 ft", 520), ("banner-table-top-a3.png", "Table-top A3 sign", 420)],
  spec=[("Roll-up standee", "80 x 200 cm portrait. Bleed 10 mm. Safe margin 40 mm at the sides and nothing important in the bottom 200 mm (it sits inside the base). Blockout PVC film, matt. Retractable base per supplier."),
        ("Tarpaulin", "6 x 3 ft (1828.8 x 914.4 mm) landscape. Bleed 20 mm. Safe margin 60 mm from every edge (hem and eyelets). 13 oz (about 440 gsm) PVC tarpaulin, matt, hemmed with eyelets."),
        ("Table-top A3", "A3 landscape 420 x 297 mm. Bleed 3 mm. Safe margin 10 mm. 250 to 300 gsm matt board for an acrylic stand, or A3 foam board."),
        ("Scale", "All print PDFs are full size, 1:1, vector, with bleed and crop marks. The 30 dpi PNGs of the roll-up and tarpaulin are proofs only."),
        ("Colours", "Blue #3167CA, deep blue #1E4691, ink #1F1F3D, pale #DDE7F8, wash #EAF0FB, white. Printer to match nearest Pantone/CMYK to #3167CA."),
        ("Message", "Headline 5 Days* BIR CAS Set-Up. Sub-line names BIR CAS and E-Invoicing (EIS) for business owners and finance teams. CTA Talk to BIR Expert Adviser. technext.asia with a QR to https://technext.asia. Singapore HQ, Taguig City, Ho Chi Minh City."),
        ("Footnote", "*5 Days is for standard technical deployments with clean, reconciled data ledgers. (copied from technext.asia, 1 Dec 2026) and: TechNext is not affiliated with the BIR."),
        ("Files", "Print PDF with bleed and crop marks plus a proof PNG for each of the three banners")],
  dls=[dl("06-technext-banner-rollup-80x200cm-print-bleed-marks-1to1.pdf", "Roll-up, print PDF 1:1", "PDF"), dl("06-technext-banner-rollup-80x200cm-proof-30dpi.png", "Roll-up, proof PNG", "PNG"),
       dl("07-technext-banner-tarpaulin-6x3ft-print-bleed-marks-1to1.pdf", "Tarpaulin, print PDF 1:1", "PDF"), dl("07-technext-banner-tarpaulin-6x3ft-proof-30dpi.png", "Tarpaulin, proof PNG", "PNG"),
       dl("08-technext-banner-table-top-a3-print-bleed-marks-1to1.pdf", "Table-top A3, print PDF 1:1", "PDF"), dl("08-technext-banner-table-top-a3-proof-300dpi.png", "Table-top A3, PNG 300 dpi", "PNG")],
  note="Please do not change the footnote or the disclaimer wording on any banner."),
]

CHECKLIST = [
 "Say what you need: item, size, quantity, material and finish (use the spec table for each item), delivery city and date.",
 "Send the PDF files, not the PNGs. The print PDFs already carry 3 mm bleed and crop marks (banners are 1:1 with 10 to 20 mm bleed).",
 "Colour: brand blue is #3167CA. Ask the printer to match the nearest Pantone or CMYK and to confirm the value before printing.",
 "Ask for a proof before the full run: a digital proof for cards and banners, a colour sample for lanyards (sublimation shifts colour), a stitched sample for embroidery.",
 "Embroidery: the supplier digitises a stitch file (DST or PES) from the vector, white thread, and sends a photo of the sample on a black blazer for approval.",
 "T-shirts: tell them silkscreen or DTF, the shirt colour, and send the placement diagram so the print lands in the right spot.",
 "Do not stretch, recolour or redraw the logo, and do not edit the banner footnote or the 'not affiliated with the BIR' line.",
 "Cards with real names: personalise them in the generator first, then send that PDF.",
 "Ask for photos of the finished run before delivery, and send questions or approvals to hello@technext.asia.",
]

PAGE_CSS = """
:root{--blue:#3167CA;--blue-700:#1E4691;--blue-300:#6FA0F5;--blue-100:#DDE7F8;--blue-050:#EAF0FB;--ink:#1F1F3D;--body:#4C4C63;--muted:#7A7A90;--line:#E3E7F0;--bg:#F6F8FC;--paper:#fff;
 --font-display:"Plus Jakarta Sans",Inter,system-ui,sans-serif;--font-body:Inter,system-ui,-apple-system,"Segoe UI",sans-serif;--r:14px;--shadow:0 1px 2px rgba(31,31,61,.06),0 18px 36px -24px rgba(31,31,61,.35)}
*{box-sizing:border-box}html,body{margin:0}html{scroll-behavior:smooth;scroll-padding-top:76px}
body{background:var(--bg);color:var(--body);font-family:var(--font-body);font-size:15px;line-height:1.6;-webkit-font-smoothing:antialiased}
a{color:var(--blue)}
.wrap{max-width:1140px;margin:0 auto;padding:0 24px}
header.top{background:#fff;border-bottom:1px solid var(--line);position:sticky;top:0;z-index:20}
header.top .wrap{display:flex;align-items:center;gap:14px;height:60px}
header.top img{height:26px;width:auto;display:block}
header.top .sep{width:1px;height:20px;background:var(--line)}
header.top b{font-family:var(--font-display);font-size:14px;color:var(--ink);white-space:nowrap}
header.top nav{margin-left:auto;display:flex;gap:4px}
header.top nav a{text-decoration:none;color:var(--body);font-weight:600;font-size:14px;padding:7px 12px;border-radius:999px;white-space:nowrap}
header.top nav a:hover{background:var(--blue-050);color:var(--blue-700)}
.hero{padding:44px 0 8px}
.hero h1{font-family:var(--font-display);font-weight:800;font-size:clamp(30px,5vw,46px);line-height:1.08;letter-spacing:-.02em;color:var(--ink);margin:0 0 10px}
.hero p{font-size:18px;color:var(--body);margin:0;max-width:640px}
.jump{display:flex;flex-wrap:wrap;gap:8px;margin:22px 0 0}
.jump a{font-weight:600;font-size:13.5px;text-decoration:none;color:var(--blue-700);background:#fff;border:1px solid var(--line);border-radius:999px;padding:8px 14px}
.jump a:hover{border-color:var(--blue);background:var(--blue-050)}
section.item{margin:34px 0 0;padding:28px;background:#fff;border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--shadow)}
section.item .num{font-family:var(--font-display);font-weight:700;font-size:12px;letter-spacing:.16em;text-transform:uppercase;color:var(--blue)}
section.item h2{font-family:var(--font-display);font-weight:800;font-size:28px;line-height:1.15;letter-spacing:-.015em;color:var(--ink);margin:4px 0 6px}
section.item .lead{margin:0 0 18px;max-width:720px}
.shots{display:flex;flex-wrap:wrap;gap:18px;align-items:flex-start;margin:0 0 22px;padding:22px;background:var(--blue-050);border-radius:12px}
.shots figure{margin:0;max-width:100%}
.shots img{display:block;max-width:100%;height:auto;border-radius:6px;box-shadow:0 18px 30px -18px rgba(31,31,61,.45),0 2px 6px rgba(31,31,61,.1);background:#fff}
.shots figcaption{font-size:12.5px;color:var(--muted);margin-top:8px}
table.spec{width:100%;border-collapse:collapse;margin:0 0 20px;font-size:14px}
table.spec th{width:170px;text-align:left;vertical-align:top;font-weight:600;color:var(--ink);padding:9px 14px 9px 0;border-top:1px solid var(--line)}
table.spec td{vertical-align:top;padding:9px 0;border-top:1px solid var(--line)}
table.spec tr:last-child th,table.spec tr:last-child td{border-bottom:1px solid var(--line)}
.dls{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 4px}
.btn{display:inline-flex;align-items:center;gap:10px;text-decoration:none;font-weight:600;font-size:13.5px;line-height:1.25;padding:10px 14px;border-radius:10px;border:1px solid var(--blue);background:#fff;color:var(--blue);transition:background .2s,transform .15s}
.btn:hover{background:var(--blue-050)}.btn:active{transform:scale(.98)}
.btn svg{width:16px;height:16px;flex:none}
.btn small{display:block;font-weight:500;font-size:11.5px;color:var(--muted)}
.btn.pdf{background:var(--blue);color:#fff;box-shadow:0 10px 22px -12px rgba(49,103,202,.6)}.btn.pdf small{color:#DDE7F8}.btn.pdf:hover{background:var(--blue-700)}
.note{font-size:13.5px;color:var(--body);margin:14px 0 0;padding:12px 14px;background:var(--blue-050);border-radius:10px}
#checklist{margin:34px 0 0;padding:28px;background:#fff;border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--shadow)}
#checklist h2{font-family:var(--font-display);font-weight:800;font-size:28px;color:var(--ink);margin:0 0 6px;letter-spacing:-.015em}
#checklist ol{margin:14px 0 0;padding:0;list-style:none;counter-reset:c;display:grid;gap:10px}
#checklist li{counter-increment:c;position:relative;padding:12px 14px 12px 52px;border:1px solid var(--line);border-radius:10px;background:var(--bg)}
#checklist li::before{content:counter(c);position:absolute;left:14px;top:11px;width:26px;height:26px;border-radius:50%;background:var(--blue);color:#fff;font:700 13px/26px var(--font-display);text-align:center}
footer{margin:34px 0 56px;font-size:13px;color:var(--muted)}
@media (max-width:640px){
 .wrap{padding:0 16px}header.top nav{display:none}.hero{padding-top:30px}
 section.item,#checklist{padding:18px 16px}.shots{padding:14px}
 table.spec,table.spec tbody,table.spec tr,table.spec th,table.spec td{display:block;width:100%}
 table.spec th{padding:10px 0 0;border-top:1px solid var(--line);border-bottom:0}table.spec td{padding:2px 0 10px;border-top:0}
 .btn{flex:1 1 100%}
}
"""

DL_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12m0 0-4-4m4 4 4-4M5 21h14"/></svg>'

def cmd_page():
    # lanyard flat crops for the page
    for colour in ("blue", "white"):
        im = Image.open(FILES / f"03-technext-lanyard-{colour}-900x20-300dpi-bleed.png").convert("RGB")
        px = im.width / (LAN_LEN + 6)       # px per mm
        x0 = round(3 * px); x1 = round((3 + 300) * px)
        crop = im.crop((x0, round(3 * px), x1, im.height - round(3 * px)))
        crop = crop.resize((1800, round(crop.height * 1800 / crop.width)), Image.LANCZOS)
        crop.save(IMG / f"lanyard-flat-{colour}.png", optimize=True)
    for f in ("plane-blue.png", "logo-h.svg"):
        shutil.copyfile(BC / f, IMG / f)
    secs = ""
    for it in ITEMS:
        figs = "".join(f'<figure><img src="img/{f}" alt="{a}" width="{w}" loading="lazy"><figcaption>{a}</figcaption></figure>' for f, a, w in it["imgs"])
        rows = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in it["spec"])
        btns = ""
        for fn, label, kind in it["dls"]:
            assert (FILES / fn).exists(), fn
            btns += f'<a class="btn{" pdf" if kind == "PDF" else ""}" href="files/{fn}" download>{DL_ICON}<span>{label}<small>{kind} &middot; {kb(FILES / fn)}</small></span></a>'
        secs += (f'<section class="item" id="{it["id"]}"><span class="num">{it["n"]}</span><h2>{it["title"]}</h2><p class="lead">{it["lead"]}</p>'
                 f'<div class="shots">{figs}</div><table class="spec">{rows}</table><div class="dls">{btns}</div><p class="note">{it["note"]}</p></section>')
    chk = "".join(f"<li>{c}</li>" for c in CHECKLIST)
    html = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>TechNext Marketing Materials</title>
<meta name="description" content="Print-ready TechNext marketing materials for printing suppliers: cards, lanyard, blazer, T-shirt and banners.">
<link rel="icon" href="img/plane-blue.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap" rel="stylesheet">
<style>{PAGE_CSS}</style>
</head>
<body>
<header class="top"><div class="wrap">
 <img src="img/logo-h.svg" alt="TechNext">
 <span class="sep"></span><b>Marketing Materials</b>
 <nav aria-label="Page"><a href="../">Branding kit</a><a href="#checklist">Send to printer</a></nav>
</div></header>
<main class="wrap">
 <section class="hero">
  <h1>TechNext Marketing Materials</h1>
  <p>Print-ready files for suppliers. Pick an item, check the spec, download the PDF and send it to the printer.</p>
  <div class="jump" aria-label="Items"><a href="#business-card">Business card</a><a href="#id-card">ID card</a><a href="#lanyard">ID lace</a><a href="#blazer">Blazer</a><a href="#tshirt">T-shirt</a><a href="#banners">Banners</a><a href="#checklist">Send to printer</a></div>
 </section>
 {secs}
 <section id="checklist"><h2>Send to printer</h2><p style="margin:0">What to tell the supplier when you ask for a quote or place the order.</p><ol>{chk}</ol></section>
 <footer>TechNext Pte. Ltd. &middot; technext.asia &middot; hello@technext.asia &middot; Internal page for suppliers, not indexed.</footer>
</main>
</body>
</html>
'''
    html.encode("ascii")   # ASCII only
    (OUT / "index.html").write_text(html, encoding="ascii")
    print("page written", len(html))

def cmd_check():
    load_expect()
    ok = True
    for pdf in sorted(FILES.glob("*.pdf")):
        d = fitz.open(str(pdf))
        exp = EXPECT.get(str(pdf))
        sizes = [(round(p.rect.width / 72 * 25.4, 2), round(p.rect.height / 72 * 25.4, 2)) for p in d]
        fonts = set()
        for p in d:
            for f in p.get_fonts():
                fonts.add((f[2], f[3].split("+")[-1]))
        imgs = sum(len(p.get_images()) for p in d)
        msg = f"{pdf.name}: pages={len(d)} size={sizes[0][0]}x{sizes[0][1]} mm"
        if exp:
            good = len(d) == exp[2] and all(abs(w - exp[0]) < 0.5 and abs(h - exp[1]) < 0.5 for w, h in sizes)
            msg += f" expected={exp[0]:.1f}x{exp[1]:.1f} {'OK' if good else 'MISMATCH'}"
            ok &= good
        type3 = [f for f in fonts if f[0] == "Type3"]
        msg += f" fonts={sorted(set(f[1] for f in fonts))} type3={len(type3)} images={imgs}"
        print(msg)
    print("ALL OK" if ok else "SOME MISMATCH")

def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()

def copy_verify(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        shutil.copyfile(src, dst)
        if md5(src) == md5(dst):
            return True
    print("MD5 MISMATCH", dst); return False

def cmd_publish():
    used_img = set(re.findall(r'src="img/([^"]+)"', (OUT / "index.html").read_text()))
    used_img |= {"plane-blue.png", "logo-h.svg"}
    bad = 0
    copy_verify(OUT / "index.html", HERE / "index.html")
    for f in sorted(FILES.iterdir()):
        bad += not copy_verify(f, HERE / "files" / f.name)
    for n in sorted(used_img):
        bad += not copy_verify(IMG / n, HERE / "img" / n)
    # Drive print folder (same names as the repo files)
    for f in sorted(FILES.iterdir()):
        bad += not copy_verify(f, DRIVE_DIR / f.name)
    print("publish done, md5 failures:", bad)


# ------------------------------------------------------------------ main
def main(args):
    load_logos(); load_expect()
    todo = args or ["all"]
    if "all" in todo: todo = ["cards", "lanyard", "garments", "banners", "page"]
    for t in todo:
        fn = globals().get(f"cmd_{t}")
        if fn: fn()
        elif t == "cards": build_cards()
        elif t == "lanyard": build_lanyard()
        else: print("unknown", t)

if __name__ == "__main__":
    main(sys.argv[1:])
