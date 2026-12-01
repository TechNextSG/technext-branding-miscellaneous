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
[style*="font-display"]{word-spacing:.05em}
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
    exact_size(pdf_print, pw, ph)
    pages2 = [f'<div style="position:absolute;left:0;top:0;width:{tw+2*bleed}mm;height:{th+2*bleed}mm;overflow:hidden">{a(bleed)}</div>' for a in arts]
    pdf_bleed = WORK / f"{tag}-bleed.pdf"
    chrome_pdf_pages(pages2, round(tw + 2 * bleed, 3), round(th + 2 * bleed, 3), css, pdf_bleed, tag + "-bleed")
    exact_size(pdf_bleed, tw + 2 * bleed, th + 2 * bleed)
    return pdf_print, pdf_bleed

def exact_size(pdf, w_mm, h_mm):
    """Chrome rounds page sizes to whole CSS pixels (up to 0.26 mm). Set every page's MediaBox/CropBox/TrimBox to the exact size, anchored top-left (only blank margin is cut)."""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import RectangleObject
    rd = PdfReader(str(pdf)); wr = PdfWriter()
    pt = lambda v: v / 25.4 * 72
    for pg in rd.pages:
        H = float(pg.mediabox.height)
        box = RectangleObject([0, H - pt(h_mm), pt(w_mm), H])
        pg.mediabox = box; pg.cropbox = box; pg.trimbox = box; pg.artbox = box; pg.bleedbox = box
        wr.add_page(pg)
    tmp = str(pdf) + ".tmp"
    with open(tmp, "wb") as f: wr.write(f)
    os.replace(tmp, str(pdf))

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
             "")

VCARD = "BEGIN:VCARD\r\nVERSION:3.0\r\nN:;;;;\r\nFN:TechNext Pte. Ltd.\r\nORG:TechNext Pte. Ltd.\r\nEMAIL;TYPE=WORK:hello@technext.asia\r\nURL:https://technext.asia\r\nEND:VCARD"
TAGLINE = "We advise first, then deliver the whole solution."   # brand line (1 Dec 2026), same as the business-cards generator
TAG_HTML = "We advise first,<br>then deliver the whole solution."
COMPANY = "TechNext Pte. Ltd."

ICONS = {
 "phone": '<svg viewBox="0 0 24 24" fill="none" stroke="#3167CA" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8.1 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z"/></svg>',
 "mail": '<svg viewBox="0 0 24 24" fill="none" stroke="#3167CA" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="2.5" y="4.5" width="19" height="15" rx="2"/><path d="m3 7 9 6.5L21 7"/></svg>',
 "web": '<svg viewBox="0 0 24 24" fill="none" stroke="#3167CA" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9.5"/><path d="M2.5 12h19M12 2.5c2.6 2.6 3.9 5.8 3.9 9.5s-1.3 6.9-3.9 9.5c-2.6-2.6-3.9-5.8-3.9-9.5S9.4 5.1 12 2.5z"/></svg>',
}

def bc_front(bleed):
    cls = "card front" + (" bleed" if bleed else "")
    n, d = qr_path(VCARD, "m")
    qr = f'<svg viewBox="0 0 {n} {n}" shape-rendering="crispEdges"><path fill="#1F1F3D" d="{d}"/></svg>'
    rows = (f'<div class="row"><span class="ic">{ICONS["phone"]}</span>+63 900 000 0000</div>'
            f'<div class="row"><span class="ic">{ICONS["mail"]}</span>name@technext.asia</div>'
            f'<div class="row"><span class="ic">{ICONS["web"]}</span>technext.asia</div>')
    return (f'<div class="{cls}"><div class="safe"><div class="grid"></div>'
        f'<div class="band"><div class="qrbox">{qr}</div><span class="cap">Scan to save</span></div>'
        f'<div class="main"><img class="logo" src="{uri("logo-h.svg")}" alt="">'
        f'<div class="who"><p class="name">Name Surname</p><div class="role">Position</div><div class="co">{COMPANY}</div></div>'
        f'<div class="rule"></div><div class="contacts">{rows}</div></div></div></div>')

def bc_back(bleed):
    cls = "card back" + (" bleed" if bleed else "")
    return (f'<div class="{cls}"><div class="safe"><div class="grid"></div>'
        '<svg class="bg" viewBox="0 0 350 200" aria-hidden="true"><defs><linearGradient id="barea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".09"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient></defs><path d="M-20 186 C 20 180, 45 168, 75 169 S 135 152, 170 152 S 235 131, 268 131 S 330 110, 370 102 L370 225 L-20 225Z" fill="url(#barea)"/><path d="M-20 186 C 20 180, 45 168, 75 169 S 135 152, 170 152 S 235 131, 268 131 S 330 110, 370 102" fill="none" stroke="#fff" stroke-opacity=".9" stroke-width="1.1" stroke-linecap="round" stroke-dasharray="3 3"/><g fill="#fff" fill-opacity=".95"><circle cx="75" cy="169" r="1.5"/><circle cx="170" cy="152" r="1.5"/><circle cx="268" cy="131" r="1.5"/></g><g stroke="#fff" stroke-opacity=".12" stroke-width=".5" stroke-dasharray="1.5 2"><line x1="75" y1="169" x2="75" y2="222"/><line x1="268" y1="131" x2="268" y2="222"/></g></svg>'
        f'<div class="center"><img class="logo" src="{uri("logo-h-white.svg")}" alt=""><div class="line"></div><div class="tag">{TAG_HTML}</div></div>'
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
        + '<svg style="position:absolute;right:-2px;top:-2px;width:46px;height:46px;overflow:visible" viewBox="0 0 100 100"><polygon points="100,0 0,44 40,60" fill="#6FA0F5"/><polygon points="100,0 40,60 60,100" fill="#3167CA"/><polygon points="40,60 60,100 30,80" fill="#1E4691"/></svg>'
        + f'<img class="idc-blogo" src="{uri("logo-h.svg")}" alt=""><div class="idc-bt">Staff identification</div>'
        f'<div class="idc-bm"><div class="idc-fl">{rows}</div>'
        f'<div class="idc-bc">{code128_svg("TN-0000")}<span>TN-0000</span></div>'
        '<div class="idc-sig"><i></i><small>Authorised signature</small></div>'
        f'<div class="idc-note">This card is the property of <b>TECHNEXT PTE. LTD.</b> and must be shown on request. If found, please return it to 261 Waterloo Street #03-36, Singapore 180261 or email hello@technext.asia.</div></div>'
        f'<div class="idc-bf"><b>technext.asia</b><small>{TAG_HTML}</small></div></div></div>')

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
        dot = lambda: f'<i style="display:block;width:9mm;height:0;border-top:0.55mm dashed {txt};opacity:.85"></i>'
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

TEE = {
 "white": dict(fill="#F8F9FC", line="#A9B2C4", seam="#BCC5D5", band="#E9EDF5", inside="#D5DBE8", ink=BLUE, edge="#0A1230", eo=.10, label="White"),
 "black": dict(fill="#202027", line="#050507", seam="#454553", band="#17171D", inside="#0C0C10", ink="#FFFFFF", edge="#000000", eo=.38, label="Black"),
 "blue": dict(fill=BLUE, line=DEEP, seam="#5B8BE0", band="#2B5DB8", inside="#1F4A98", ink="#FFFFFF", edge="#0A1E4A", eo=.22, label="Blue"),
}
CX = 440
def mir(p): return (2 * CX - p[0], p[1])

def half_outline(start, segs):
    """left half as given, right half mirrored back up -> one closed symmetric outline"""
    f = lambda p: f"{p[0]:g},{p[1]:g}"
    d = "M" + f(start); starts = []; cur = start
    for s in segs:
        starts.append(cur)
        if s[0] == "L": d += " L" + f(s[1]); cur = s[1]
        else: d += f" C{f(s[1])} {f(s[2])} {f(s[3])}"; cur = s[3]
    for s, st in zip(reversed(segs), reversed(starts)):
        m = mir(st)
        if s[0] == "L": d += " L" + f(m)
        else: d += f" C{f(mir(s[2]))} {f(mir(s[1]))} {f(m)}"
    return d

def sym(det):
    return f'<g>{det}</g><g transform="translate({2*CX},0) scale(-1,1)">{det}</g>'

TEE_SEGS = [("L", (336, 60)), ("C", (300, 64), (250, 76), (212, 90)), ("C", (180, 104), (110, 150), (36, 198)), ("L", (123, 344)),
            ("L", (182, 314)), ("C", (180, 420), (178, 600), (181, 746)), ("C", (182, 752), (190, 756), (206, 756)), ("L", (CX, 757))]

def tee_body(colour, view):
    c = TEE[colour]; g = f"t{colour}{view}"
    if view == "front":
        outer = "M336,60 C334,122 386,156 440,156 C494,156 546,122 544,60"
        inner = "M358,60 C358,106 396,134 440,134 C484,134 522,106 522,60"
        irev = "C522,106 484,134 440,134 C396,134 358,106 358,60"
    else:
        outer = "M336,60 C340,88 396,106 440,106 C484,106 540,88 544,60"
        inner = "M358,60 C362,76 400,86 440,86 C480,86 518,76 522,60"
        irev = "C518,76 480,86 440,86 C400,86 362,76 358,60"
    sil = half_outline((358, 60), TEE_SEGS) + f" L522,60 {irev} Z"
    band = outer + f" L522,60 {irev} Z"
    inside = ""
    if view == "front":   # inside of the back panel seen through the neck opening
        inside = (f'<path d="M358,60 C364,78 400,86 440,86 C480,86 516,78 522,60 {irev} Z" fill="{c["inside"]}"/>'
                  f'<path d="M358,60 C364,78 400,86 440,86 C480,86 516,78 522,60 L522,74 C516,92 480,100 440,100 C400,100 364,92 358,74 Z" fill="{c["band"]}" stroke="{c["line"]}" stroke-width="1.4" stroke-linejoin="round"/>')
    ts = {"front": "M341,74 C340,124 390,150 440,150 C490,150 540,124 539,74", "back": "M341,70 C346,90 398,100 440,100 C482,100 534,90 539,70"}[view]
    sleeve = "M212,90 C190,98 100,142 36,198 L123,344 L182,314 C232,262 236,150 212,90 Z"
    det = (f'<path d="{sleeve}" fill="{c["edge"]}" fill-opacity="{c["eo"]*0.25:.3f}"/>'
           f'<path d="M212,90 C236,150 232,262 182,314" fill="none" stroke="{c["edge"]}" stroke-opacity=".07" stroke-width="9" stroke-linecap="round"/>'
           f'<path d="M212,90 C236,150 232,262 182,314" fill="none" stroke="{c["seam"]}" stroke-width="2.2"/>'
           f'<path d="M49.7,189.8 L136.7,335.8" fill="none" stroke="{c["seam"]}" stroke-width="2" stroke-dasharray="6 4"/>'
           f'<path d="M184,728 L{CX},728" fill="none" stroke="{c["seam"]}" stroke-width="2" stroke-dasharray="6 4"/>'
           f'<path d="M182,314 C202,300 214,290 222,280" fill="none" stroke="{c["edge"]}" stroke-opacity=".12" stroke-width="2.4" stroke-linecap="round"/>'
          )
    shade = (f'<linearGradient id="{g}h" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{c["edge"]}" stop-opacity="{c["eo"]}"/><stop offset=".12" stop-color="{c["edge"]}" stop-opacity="{c["eo"]*0.25:.3f}"/>'
             f'<stop offset=".24" stop-color="{c["edge"]}" stop-opacity="0"/><stop offset=".76" stop-color="{c["edge"]}" stop-opacity="0"/>'
             f'<stop offset=".88" stop-color="{c["edge"]}" stop-opacity="{c["eo"]*0.25:.3f}"/><stop offset="1" stop-color="{c["edge"]}" stop-opacity="{c["eo"]}"/></linearGradient>'
             f'<linearGradient id="{g}v" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="{0.10 if colour != "white" else 0.0}"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="{c["edge"]}" stop-opacity="{c["eo"]*0.25:.3f}"/></linearGradient>')
    return (f'<defs>{shade}</defs><path d="{sil}" fill="{c["fill"]}" stroke="{c["line"]}" stroke-width="2.6" stroke-linejoin="round"/>'
            f'<path d="{sil}" fill="url(#{g}h)"/><path d="{sil}" fill="url(#{g}v)"/>'
            f'{inside}{sym(det)}'
            f'<path d="{band}" fill="{c["band"]}" stroke="{c["line"]}" stroke-width="2" stroke-linejoin="round"/>'
            f'<path d="{ts}" fill="none" stroke="{c["seam"]}" stroke-width="1.8" stroke-dasharray="5 4"/>'
            f'<path d="{inner}" fill="none" stroke="{c["line"]}" stroke-width="1.6"/>')

def tee_svg(colour, view, with_art=True, w="100%", extra=""):
    ink = TEE[colour]["ink"]
    art = logo_g(CX + 100 - 45, 60 + 90, 90, ink) if (with_art and view == "front") else ""   # FRONT left chest only; back stays blank
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 800" style="width:{w};display:block">{tee_body(colour, view)}{art}{extra}</svg>'

# ---------------- black jacket (simple zip-up, flat drawing)
JK = dict(fill="#1A1A20", line="#040406", seam="#3F3F4C", rib="#121217", inside="#0B0B0F", hl="#2B2B35")
JK_SEGS = [("C", (320, 64), (262, 80), (196, 100)), ("L", (31, 677)), ("L", (114, 701)), ("L", (150, 322)), ("C", (148, 440), (148, 600), (153, 694)), ("L", (CX, 694))]

def jacket_svg(view="front", with_logo=True, logo_w=75, w="100%", extra=""):
    c = JK
    sil = half_outline((365, 60), JK_SEGS) + " Z"
    ribs = "".join(f'<path d="M{x:g},646 L{x:g},694" stroke="{c["seam"]}" stroke-width="1.6" opacity=".7"/>' for x in range(160, 440, 12))
    cuff = ""
    for i in range(1, 8):
        t = i / 8
        ax, ay = 31 + 83 * t, 677 + 24 * t
        bx, by = 48 + 72 * t, 617 + 22 * t
        cuff += f'<path d="M{ax:.1f},{ay:.1f} L{bx:.1f},{by:.1f}" stroke="{c["seam"]}" stroke-width="1.6" opacity=".7"/>'
    det = (f'<path d="M199,110 C228,172 214,260 150,322" fill="none" stroke="#000" stroke-opacity=".25" stroke-width="9" stroke-linecap="round"/>'
           f'<path d="M199,110 C228,172 214,260 150,322" fill="none" stroke="{c["seam"]}" stroke-width="2.4"/>'
           f'<path d="M31,677 L114,701 L120,639 L48,617 Z" fill="{c["rib"]}" stroke="{c["seam"]}" stroke-width="2" stroke-linejoin="round"/>{cuff}'
           f'<path d="M153,646 L{CX},646 L{CX},694 L153,694 Z" fill="{c["rib"]}" stroke="{c["seam"]}" stroke-width="2"/>{ribs}'
           f'<path d="M150,322 C148,440 148,560 153,646" fill="none" stroke="{c["seam"]}" stroke-width="1.6" opacity=".8"/>')
    if view == "front":
        det += (f'<path d="M206,470 L224,612" stroke="#000" stroke-width="12" stroke-linecap="round"/><path d="M206,470 L224,612" stroke="{c["seam"]}" stroke-width="2.2" stroke-linecap="round" fill="none"/>'
                f'<path d="M213,468 L231,610" stroke="{c["seam"]}" stroke-width="1.6" fill="none" opacity=".8"/>')
        collar = (f'<path d="M382,24 C395,2 485,2 498,24 C460,34 420,34 382,24 Z" fill="{c["inside"]}" stroke="{c["seam"]}" stroke-width="2"/>'
                  f'<path d="M365,60 C360,48 368,30 382,24 C420,34 460,34 498,24 C512,30 520,48 515,60 C508,90 472,106 440,106 C408,106 372,90 365,60 Z" fill="{c["hl"]}" stroke="{c["line"]}" stroke-width="2.4" stroke-linejoin="round"/>'
                  f'<path d="M372,62 C380,86 410,98 440,98 C470,98 500,86 508,62" fill="none" stroke="{c["seam"]}" stroke-width="1.8" stroke-dasharray="5 4"/>')
        zip_ = (f'<path d="M{CX},104 L{CX},646" stroke="#000" stroke-width="13"/><path d="M{CX-5},106 L{CX-5},694 M{CX+5},106 L{CX+5},694" stroke="{c["seam"]}" stroke-width="1.8" fill="none"/>'
                f'<path d="M{CX},108 L{CX},694" stroke="#8C8C9A" stroke-width="2.2" stroke-dasharray="2.2 2.8" fill="none"/>'
                f'<rect x="{CX-8}" y="100" width="16" height="16" rx="4" fill="#5A5A68" stroke="#000" stroke-width="1.4"/>'
                f'<path d="M{CX-5},116 L{CX-5},142 Q{CX-5},148 {CX},148 Q{CX+5},148 {CX+5},142 L{CX+5},116 Z" fill="#6A6A78" stroke="#000" stroke-width="1.4"/><ellipse cx="{CX}" cy="132" rx="2.4" ry="5" fill="#0B0B0F"/>')
        logo = logo_g(CX + 100 - logo_w / 2, 60 + 140, logo_w, "#FFFFFF") if with_logo else ""
        body = f'{sym(det)}{collar}{zip_}{logo}'
    else:
        yoke = f'<path d="M205,150 C330,176 550,176 675,150" fill="none" stroke="{c["seam"]}" stroke-width="2"/><path d="M{CX},170 L{CX},646" stroke="{c["seam"]}" stroke-width="1.6" fill="none" opacity=".8"/>'
        collar = (f'<path d="M365,60 C362,50 365,34 374,26 C410,20 470,20 506,26 C515,34 518,50 515,60 C490,72 465,76 440,76 C415,76 390,72 365,60 Z" fill="{c["hl"]}" stroke="{c["line"]}" stroke-width="2.4" stroke-linejoin="round"/>'
                  f'<path d="M372,56 C395,66 415,70 440,70 C465,70 485,66 508,56" fill="none" stroke="{c["seam"]}" stroke-width="1.8" stroke-dasharray="5 4"/>')
        body = f'{sym(det)}{yoke}{collar}'
    shade = ('<linearGradient id="jh" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#000" stop-opacity=".35"/><stop offset=".1" stop-color="#000" stop-opacity=".08"/><stop offset=".3" stop-color="#fff" stop-opacity=".03"/>'
             '<stop offset=".5" stop-color="#fff" stop-opacity=".05"/><stop offset=".7" stop-color="#fff" stop-opacity=".03"/><stop offset=".9" stop-color="#000" stop-opacity=".08"/><stop offset="1" stop-color="#000" stop-opacity=".35"/></linearGradient>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 730" style="width:{w};display:block"><defs>{shade}</defs>'
            f'<path d="{sil}" fill="{c["fill"]}" stroke="{c["line"]}" stroke-width="2.6" stroke-linejoin="round"/><path d="{sil}" fill="url(#jh)"/>{body}{extra}</svg>')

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

def build_jacket():
    n = "04"; stats = {}
    for wmm in (75, 90):
        h = wmm * LOGO_AR
        solid_logo_svg_file(FILES / f"{n}-technext-jacket-logo-{wmm}mm-white-thread.svg", "#FFFFFF", wmm)
        inner = f'<svg viewBox="0 0 1275 176" style="width:{wmm}mm;height:{h:.3f}mm;display:block">{svg_inner("logo-h-white.svg", "#000000")}</svg>'
        pdf = art_pdf(inner, wmm, round(h, 3), f"jacket-logo-{wmm}")
        nm = f"{n}-technext-jacket-logo-{wmm}mm-vector.pdf"
        shutil.copyfile(pdf, FILES / nm); expect(FILES / nm, wmm, round(h, 3), 1)
        stats[wmm] = thinnest_mm("logo-h-white.svg", wmm)
    (OUT / "stats-blazer.json").write_text(json.dumps(stats))
    html = (f'<div style="position:absolute;inset:0;background:#EAF0FB"><div style="position:absolute;left:4mm;top:4mm;width:140mm">{jacket_svg("front")}</div>'
            f'<div style="position:absolute;left:152mm;top:4mm;width:140mm">{jacket_svg("back")}</div></div>')
    pdf = garment_doc(html, 296, 128, "jacket-mock")
    pdf_png(pdf, IMG / "jacket-mockup.png", 150, 0)
    shutil.copyfile(IMG / "jacket-mockup.png", FILES / f"{n}-technext-jacket-mockup.png")
    lh = 75 * LOGO_AR
    lx = CX + 100
    dg = (cl(CX, 10, 720) + f'<path d="M365,60 L515,60" stroke="{PINK}" stroke-width="2" stroke-dasharray="3 5"/>' +
          dim_v(610, 60, 200, "140 mm", left=False) +
          f'<path d="M{lx-37.5},200 L610,200" stroke="{PINK}" stroke-width="1.2" stroke-dasharray="3 4"/>' +
          f'<rect x="{lx-37.5}" y="200" width="75" height="{lh:.2f}" fill="none" stroke="{PINK}" stroke-width="1" stroke-dasharray="4 3"/>' +
          dim_h(lx - 37.5, lx + 37.5, 245, "75 mm", above=False) +
          dim_h(CX, lx, 300, "100 mm to logo centre", above=False))
    sheet = (f'<div style="position:absolute;inset:0;background:#fff;font-family:Inter">'
             f'<div style="position:absolute;left:12mm;top:9mm;font:800 15pt var(--font-display);color:{INK}">TechNext black jacket - embroidery placement (front only)</div>'
             f'<div style="position:absolute;left:12mm;top:18mm;font-size:8.5pt;color:#4C4C63">Left chest logo 75 mm wide (alt 90 mm), white thread. Back: blank, no print. Size M flat lay, 1 unit = 1 mm. Indicative: supplier to confirm on the actual garment.</div>'
             f'<div style="position:absolute;left:8mm;top:26mm;width:172mm">{jacket_svg("front", w="100%", extra=dg)}</div>'
             f'<div style="position:absolute;left:190mm;top:32mm;width:98mm;font-size:8.5pt;line-height:1.55;color:{INK}">'
             f'<b style="font-family:var(--font-display)">Main logo (left chest)</b><br>Horizontal logo, width 75 mm (alt 90 mm), height {lh:.1f} mm.<br>Top edge 140 mm below the shoulder-neck point (HPS), centre 100 mm from centre front on the wearer\'s left (the right side of the front view).<br><br>'
             f'<b style="font-family:var(--font-display)">Thread</b><br>White on black. Embroiderer to match the nearest thread to white. Logo artwork is flat single colour, no gradients.<br><br>'
             f'<b style="font-family:var(--font-display)">Back and sleeves</b><br>Blank. No embroidery or print on the back, sleeves, collar or cuffs.</div></div>')
    pdf = garment_doc(sheet, 297, 210, "jacket-place")
    nm = f"{n}-technext-jacket-placement-diagram.pdf"
    shutil.copyfile(pdf, FILES / nm); expect(FILES / nm, 297, 210, 1)
    pdf_png(pdf, IMG / "jacket-placement.png", 130, 0)
    save_expect()

def build_tshirt():
    n = "05"
    for colour, fill in (("blue", BLUE), ("white", "#FFFFFF")):
        h = 90 * LOGO_AR
        solid_logo_svg_file(FILES / f"{n}-technext-tshirt-chest-logo-90mm-{colour}-print.svg", fill, 90)
        inner = f'<svg viewBox="0 0 1275 176" style="width:90mm;height:{h:.3f}mm;display:block">{svg_inner("logo-h-white.svg", fill)}</svg>'
        pdf = art_pdf(inner, 90, round(h, 3), f"tee-chest-{colour}")
        nm = f"{n}-technext-tshirt-chest-logo-90mm-{colour}-print"
        shutil.copyfile(pdf, FILES / f"{nm}.pdf"); expect(FILES / f"{nm}.pdf", 90, round(h, 3), 1)
        pdf_png(pdf, FILES / f"{nm}-300dpi.png", 300, 0, alpha=True)
    for colour in ("white", "black", "blue"):
        html = (f'<div style="position:absolute;inset:0;background:#EAF0FB"><div style="position:absolute;left:4mm;top:6mm;width:140mm">{tee_svg(colour, "front")}</div>'
                f'<div style="position:absolute;left:152mm;top:6mm;width:140mm">{tee_svg(colour, "back")}</div></div>')
        pdf = garment_doc(html, 296, 138, f"tee-mock-{colour}")
        pdf_png(pdf, IMG / f"tshirt-mockup-{colour}.png", 150, 0)
        shutil.copyfile(IMG / f"tshirt-mockup-{colour}.png", FILES / f"{n}-technext-tshirt-mockup-{colour}-shirt.png")
    lx = CX + 100; lh = 90 * LOGO_AR
    f_extra = (cl(CX, 6, 780) + f'<path d="M150,60 L{CX+175},60" stroke="{PINK}" stroke-width="2" stroke-dasharray="3 5"/>' +
               f'<text x="170" y="48" font-family="Inter" font-weight="600" font-size="19" fill="{PINK}">shoulder-neck point (HPS) line</text>' +
               dim_v(640, 60, 150, "90 mm", left=False) + f'<path d="M{lx-45},150 L640,150" stroke="{PINK}" stroke-width="1.2" stroke-dasharray="3 4"/>' +
               f'<rect x="{lx-45}" y="150" width="90" height="{lh:.2f}" fill="none" stroke="{PINK}" stroke-width="1" stroke-dasharray="4 3"/>' +
               dim_h(lx - 45, lx + 45, 200, "90 mm", above=False) + dim_h(CX, lx, 262, "100 mm to logo centre", above=False))
    sheet = (f'<div style="position:absolute;inset:0;background:#fff">'
             f'<div style="position:absolute;left:12mm;top:9mm;font:800 15pt var(--font-display);color:{INK}">TechNext T-shirt - print placement (front only)</div>'
             f'<div style="position:absolute;left:12mm;top:18mm;font-size:8.5pt;color:#4C4C63">Left chest logo 90 mm wide. Back: blank, no print. Adult size M flat lay, 1 unit = 1 mm. Indicative: confirm on the garment size run.</div>'
             f'<div style="position:absolute;left:8mm;top:26mm;width:172mm">{tee_svg("white", "front", w="100%", extra=f_extra)}</div>'
             f'<div style="position:absolute;left:190mm;top:32mm;width:98mm;font-size:8.5pt;line-height:1.55;color:{INK}">'
             f'<b style="font-family:var(--font-display)">Front</b><br>Logo 90 mm x {lh:.1f} mm, one flat colour. Top edge 90 mm below the shoulder-neck point (HPS), centre 100 mm from centre front on the wearer\'s left (the right side of the front view).<br><br>'
             f'<b style="font-family:var(--font-display)">Colourways</b><br>White shirt: blue logo #3167CA.<br>Black shirt: white logo.<br>Blue shirt #3167CA: white logo.<br><br>'
             f'<b style="font-family:var(--font-display)">Back</b><br>Blank. No print on the back, sleeves or collar.<br><br>'
             f'<b style="font-family:var(--font-display)">Method</b><br>Silkscreen or DTF, single flat colour. Printer: match to a hard proof; we approve the proof before the run.</div></div>')
    pdf = garment_doc(sheet, 297, 210, "tee-place")
    nm = f"{n}-technext-tshirt-placement-diagram.pdf"
    shutil.copyfile(pdf, FILES / nm); expect(FILES / nm, 297, 210, 1)
    pdf_png(pdf, IMG / "tshirt-placement.png", 130, 0)
    save_expect()

def cmd_garments():
    build_jacket(); build_tshirt()


# ------------------------------------------------------------------ brand system: Flight path + Paper fold (no mascot on print)
OFFICES = "Singapore HQ &middot; Taguig City &middot; Ho Chi Minh City"
SUBLINE = "BIR CAS and E-Invoicing (EIS) set-up for business owners and finance teams."
CTA = "Talk to BIR Expert Adviser"
CTA_BRAND = "Talk to an Expert Adviser"
SITE_URL = "https://technext.asia"
BRAND_LINES = ("We advise first,", "then deliver the", "whole solution.")
SERVICES3 = ("Business systems", "BIR compliance", "AI automation")
NOTAFF = DISCLAIMER

def U(n):
    return f"calc(var(--u)*{n:.3f})"

def grid_svg(color, op, w_u, h_u, step=6, uid="g"):
    return (f'<svg style="position:absolute;left:0;top:0;width:{U(w_u)};height:{U(h_u)}" viewBox="0 0 {w_u} {h_u}" preserveAspectRatio="none">'
            f'<defs><pattern id="gp{uid}" width="{step}" height="{step}" patternUnits="userSpaceOnUse"><path d="M{step} 0H0V{step}" fill="none" stroke="{color}" stroke-opacity="{op}" stroke-width="0.12"/></pattern></defs>'
            f'<rect width="{w_u}" height="{h_u}" fill="url(#gp{uid})"/></svg>')

def qr_card(size_u):
    return (f'<div style="width:{U(size_u)};height:{U(size_u)};background:#fff;border-radius:{U(size_u*0.07)};padding:{U(size_u*0.09)};flex:none">'
            f'{qr_svg(SITE_URL, INK, "q")}</div>')

def pill(text, fs, bg, fg, padx=None, h=None):
    padx = padx if padx is not None else fs * 1.5
    h = h if h is not None else fs * 2.5
    return (f'<div style="display:inline-flex;align-items:center;height:{U(h)};padding:0 {U(padx)};border-radius:{U(h/2)};background:{bg};color:{fg};'
            f'font-family:var(--font-display);font-weight:800;font-size:{U(fs)};white-space:nowrap">{text}</div>')

# Paper fold: the plane cut into three flat facets (flat tones, no gradients). Box 100 x 100, nose top right.
FOLD_PTS = ("100,0 0,44 40,60", "100,0 40,60 60,100", "40,60 60,100 30,80")
FOLD_TONES = {"white": (LIGHT, BLUE, DEEP), "blue": (PALE, LIGHT, DEEP), "pale": (LIGHT, BLUE, DEEP)}

def fold(left, top, size, rot=-8, ground="white"):
    t = FOLD_TONES[ground]
    polys = "".join(f'<polygon points="{p}" fill="{t[i]}" stroke="{t[i]}" stroke-width=".4" stroke-linejoin="round"/>' for i, p in enumerate(FOLD_PTS))
    return (f'<svg style="position:absolute;left:{U(left)};top:{U(top)};width:{U(size)};height:{U(size)};overflow:visible;transform:rotate({rot}deg);transform-origin:50% 50%" viewBox="0 0 100 100">{polys}</svg>')

_RID = [0]
def pmark(x, y, size, rot, color):
    return f'<g transform="translate({x:.3f} {y:.3f}) rotate({rot:.2f}) scale({size/210:.5f}) translate(-105 -88)">{svg_inner("plane-white.svg", color)}</g>'

def route(left, top, w, h, d, sw, col="#fff", over=None, start=None, end=None, dash=True):
    """Flight path: a crisp curved route line. d = path in local units. over = (colour, polygon points) drawn on top inside that polygon (line changes colour across a panel).
    start = (x,y) dot, end = (x,y,rot,size) plane marker."""
    _RID[0] += 1; rid = _RID[0]
    da = f' stroke-dasharray="{sw*2.6:.3f} {sw*2.4:.3f}"' if dash else ""
    st = f'fill="none" stroke-width="{sw}" stroke-linecap="round"{da}'
    inner = f'<path d="{d}" stroke="{col}" {st}/>'
    mk = ""
    if start: mk += f'<circle cx="{start[0]}" cy="{start[1]}" r="{sw*1.6:.3f}" fill="{col}"/>'
    if end: mk += pmark(end[0], end[1], end[3], end[2], col)
    inner += mk
    if over:
        oc, pts = over
        inner += (f'<clipPath id="rc{rid}"><polygon points="{pts}"/></clipPath><g clip-path="url(#rc{rid})"><path d="{d}" stroke="{oc}" {st}/>'
                  + (f'<circle cx="{start[0]}" cy="{start[1]}" r="{sw*1.6:.3f}" fill="{oc}"/>' if start else "")
                  + (pmark(end[0], end[1], end[3], end[2], oc) if end else "") + '</g>')
    return (f'<svg style="position:absolute;left:{U(left)};top:{U(top)};width:{U(w)};height:{U(h)};overflow:visible" viewBox="0 0 {w:.3f} {h:.3f}">{inner}</svg>')

def brand_head(colors, f, lh=0.99):
    """oversized brand line, tight leading, 'whole solution.' is the one highlighted phrase"""
    c1, c2 = colors
    punct = lambda s: f'{s[:-1]}<span style="margin-left:-.05em">{s[-1]}</span>'
    return (f'<div style="font-family:var(--font-display);font-weight:800;font-size:{U(f)};line-height:{U(f*lh)};letter-spacing:-.025em;word-spacing:.07em;white-space:nowrap">'
            f'<div style="color:{c1}">{punct(BRAND_LINES[0])}</div><div style="color:{c1}">{BRAND_LINES[1]}</div><div style="color:{c2}">{punct(BRAND_LINES[2])}</div></div>')

def url_block(label_c, url_c, off_c, s, align="left"):
    return (f'<div style="text-align:{align}"><div style="font-family:var(--font-display);font-weight:700;font-size:{U(2.4*s)};letter-spacing:.24em;text-transform:uppercase;color:{label_c}">Scan to visit</div>'
            f'<div style="margin-top:{U(0.9*s)};font-family:var(--font-display);font-weight:800;font-size:{U(6.0*s)};letter-spacing:.01em;color:{url_c};line-height:1.05">technext.asia</div>'
            f'<div style="margin-top:{U(1.3*s)};font-family:var(--font-display);font-weight:700;font-size:{U(2.7*s)};line-height:1.35;color:{off_c}">Singapore HQ &middot; Taguig City<br>Ho Chi Minh City</div></div>')

def services_vertical(fs, color, line, w_u):
    items = "".join(f'<div style="font-family:var(--font-display);font-weight:700;font-size:{U(fs)};color:{color};white-space:nowrap;padding:{U(fs*0.42)} 0;border-top:{U(fs*0.07)} solid {line}">{s}</div>' for s in SERVICES3)
    return f'<div style="width:{U(w_u)};border-bottom:{U(fs*0.07)} solid {line}">{items}</div>'

def brand_port(W, H, b):
    """roll-up 80 x 200 cm. 1 unit = 8 mm (W/100). Visible area ends at 225 u. Concept: the plane is folded paper taking off from the blue base; its flight path rises from the call to action."""
    u = W / 100.0; Hu = H / u; bu = b / u; Wf = W / u + 2 * bu; Hf = Hu + 2 * bu
    mx = 8
    y0 = lambda x: 138 - 26 * x / 100.0
    tp = [(-bu, y0(-bu)), (100 + bu, y0(100 + bu)), (100 + bu, Hu + bu), (-bu, Hu + bu)]
    ptxt = " ".join(f"{x:.2f},{y:.2f}" for x, y in tp)
    panel = (f'<svg style="position:absolute;left:0;top:0;width:{U(Wf)};height:{U(Hf)}" viewBox="0 0 {Wf:.3f} {Hf:.3f}" preserveAspectRatio="none">'
             f'<polygon points="{" ".join(f"{x+bu:.3f},{y+bu:.3f}" for x, y in tp)}" fill="{BLUE}"/></svg>')
    d = "M75,181.5 C93,181.5 95.5,170 95.3,150 C95.1,128 90,115 70,111"
    return (f'<div style="--u:{u:.5f}mm;position:absolute;inset:0;background:linear-gradient(180deg,#FFFFFF 0%,{WASH} 100%);overflow:hidden">'
            f'<div style="position:absolute;left:0;top:0;width:100%;height:{U(bu+110)}">{grid_svg(BLUE, .07, Wf, bu+110, 7, "bp")}</div>'
            f'{panel}'
            f'<div style="position:absolute;left:{U(bu)};top:{U(bu)};width:{U(100)};height:{U(Hu)}">'
            f'<div style="position:absolute;left:{U(mx)};top:{U(8)}">{inline_svg("logo-h.svg", U(44), U(44*LOGO_AR))}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(21)}">{brand_head((INK, BLUE), 8.9)}</div>'
            f'{fold(27, 50, 62, -6, "white")}'
            f'{route(0, 0, 100, Hu, d, 0.7, BLUE, over=("#fff", ptxt), start=(75, 181.5), end=(67.5, 110.7, 234, 3.4))}'
            f'<div style="position:absolute;left:{U(mx)};top:{U(146)};width:{U(100-2*mx)}">{services_vertical(3.9, "#fff", "rgba(255,255,255,.35)", 100-2*mx)}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(176)}">{pill(CTA_BRAND, 4.1, "#fff", BLUE, 4.6, 11.5)}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(194)};display:flex;align-items:center;gap:{U(5)}">{qr_card(27)}{url_block(PALE, "#fff", "#fff", 1.0)}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(224)};font-family:var(--font-body);font-weight:600;font-size:{U(2.3)};color:{PALE}">{NOTAFF}</div>'
            f'</div></div>')

def route_services(f, Lw, mx, fs, colour, dot_ring, label=None):
    """three services as stops on one dashed route: dot, label under it. Returns (html, y of the route line within the block)"""
    colw = (Lw - 2 * mx) / 3
    stops = "".join(
        f'<div style="position:absolute;left:{U(i*colw)};top:0"><div style="width:{U(fs*0.95)};height:{U(fs*0.95)};border-radius:50%;background:{colour};box-shadow:0 0 0 {U(fs*0.28)} {dot_ring}"></div>'
        f'<div style="margin-top:{U(fs*0.65)};font-family:var(--font-display);font-weight:700;font-size:{U(fs)};color:{label or DEEP};white-space:nowrap">{s}</div></div>' for i, s in enumerate(SERVICES3))
    return f'<div style="position:relative;height:{U(fs*3.1)};width:{U(Lw-2*mx)}">{stops}</div>'

def brand_land(W, H, b, lw=0.6):
    """landscape brand banner (tarpaulin, table-top). 1 unit = H/100. Concept: a flight path runs left to right through the three services (the stops) into a blue panel where the folded plane flies off the edge."""
    u = H / 100.0; Wu = W / u; bu = b / u; Wf = Wu + 2 * bu; Hf = 100 + 2 * bu
    Lw = Wu * lw; Pw = Wu - Lw
    mx = 0.065 * Lw
    f = (Lw - 2 * mx) / 9.35
    px = bu + Lw
    pl = f"M{px+7:.3f} 0 Q{px-5:.3f} {Hf/2:.3f} {px+7:.3f} {Hf:.3f} L{Wf:.3f} {Hf:.3f} L{Wf:.3f} 0Z"
    panel = (f'<svg style="position:absolute;left:0;top:0;width:{U(Wf)};height:{U(Hf)}" viewBox="0 0 {Wf:.3f} {Hf:.3f}" preserveAspectRatio="none"><path d="{pl}" fill="{BLUE}"/></svg>')
    fs = f * 0.33
    hd_top = 15
    hd_h = 3 * f * 0.99
    rt_top = hd_top + hd_h + (f * 0.45 if W > 1000 else f * 0.8)
    ry = rt_top + fs * 0.475                      # y of the route line (dot centres)
    fsz = Pw * 1.02
    fl, ft = Lw + Pw * 0.17, 100 * 0.07
    tail = (fl + 0.0, ft + 0.44 * fsz)            # left wing tip (approx., before the small rotation)
    qs = min(f * 1.2, 13)
    # route runs from the first stop to the plane's wing tip; white where it crosses the panel
    d = f"M{mx+fs*0.47:.2f},{ry:.2f} L{tail[0]-1:.2f},{ry:.2f}"
    clip_poly = f"{Lw+4:.2f},-5 {Wu+bu:.2f},-5 {Wu+bu:.2f},105 {Lw+4:.2f},105"
    cta_top = min(rt_top + fs * 3.1 + f * 0.9, 93 - qs - f * 0.8 - f * 0.4)
    return (f'<div style="--u:{u:.5f}mm;position:absolute;inset:0;background:linear-gradient(180deg,#FFFFFF 0%,{WASH} 100%);overflow:hidden">'
            f'<div style="position:absolute;left:0;top:0;width:{U(px)};height:100%">{grid_svg(BLUE, .07, px, Hf, 6 if W < 1000 else 7, "bl")}</div>'
            f'{panel}'
            f'<div style="position:absolute;left:{U(bu)};top:{U(bu)};width:{U(Wu)};height:{U(100)}">'
            f'<div style="position:absolute;left:{U(mx)};top:{U(7)}">{inline_svg("logo-h.svg", U(f*3.4), U(f*3.4*LOGO_AR))}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(hd_top)}">{brand_head((INK, BLUE), f)}</div>'
            f'{fold(fl, ft, fsz, -8, "blue")}'
            f'{route(0, 0, Wu, 100, d, f*0.05, DEEP, over=("#fff", clip_poly))}'
            f'<div style="position:absolute;left:{U(mx)};top:{U(rt_top)}">{route_services(f, Lw, mx, fs, BLUE, PALE)}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(cta_top)}">{pill(CTA_BRAND, f*0.31, BLUE, "#fff", f*0.46, f*0.8)}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(93-qs)};display:flex;align-items:center;gap:{U(f*0.4)}">{qr_card(qs)}'
            f'<div><div style="font-family:var(--font-display);font-weight:800;font-size:{U(f*0.52)};color:{BLUE};line-height:1.05">technext.asia</div>'
            f'<div style="margin-top:{U(f*0.12)};font-family:var(--font-display);font-weight:700;font-size:{U(f*0.235)};color:{DEEP};line-height:1.35">{OFFICES}</div>'
            f'<div style="margin-top:{U(f*0.1)};font-family:var(--font-body);font-weight:600;font-size:{U(f*0.2)};color:#4C4C63">{NOTAFF}</div></div></div>'
            f'</div></div>')

def banner_tarp(W, H, b):
    return brand_land(W, H, b, 0.585)

def banner_a3(W, H, b):
    return brand_land(W, H, b, 0.60)

def brand_booth(W, H, b):
    """booth back wall 3000 x 2400 mm, full blue. 1 unit = H/100 (24 mm). Giant paper-fold facets on the right; a flight path swoops from the plane to the QR and URL."""
    u = H / 100.0; Wu = W / u; bu = b / u; Wf = Wu + 2 * bu; Hf = 100 + 2 * bu
    mx = 8; Lw = 70
    f = (Lw - mx) / 9.35
    d = "M104,69 C102,88 92,95 80,93"
    return (f'<div style="--u:{u:.5f}mm;position:absolute;inset:0;background:{BLUE};overflow:hidden">'
            f'<div style="position:absolute;left:0;top:0;width:100%;height:100%">{grid_svg("#fff", .07, Wf, Hf, 7, "bw")}</div>'
            f'<div style="position:absolute;left:{U(bu)};top:{U(bu)};width:{U(Wu)};height:{U(100)}">'
            f'<div style="position:absolute;left:{U(mx)};top:{U(8)}">{inline_svg("logo-h-white.svg", U(36), U(36*LOGO_AR))}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(20)}">{brand_head(("#fff", "#BCD3FA"), f)}</div>'
            f'{fold(70, 8, 62, -8, "blue")}'
            f'<div style="position:absolute;left:{U(mx)};top:{U(56)}">{route_services(f, 100, mx, 2.5, "#fff", "rgba(255,255,255,.3)", "#fff")}</div>'
            f'{route(0, 0, Wu, 100, "M9.2,57.2 L69,57.2", 0.3, "#fff")}'
            f'<div style="position:absolute;left:{U(mx)};top:{U(70)}">{pill(CTA_BRAND, 3.2, "#fff", BLUE, 3.6, 8.2)}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(82)};display:flex;align-items:center;gap:{U(3.5)}">{qr_card(12)}'
            f'<div><div style="font-family:var(--font-display);font-weight:800;font-size:{U(4.6)};color:#fff;line-height:1.05">technext.asia</div>'
            f'<div style="margin-top:{U(.9)};font-family:var(--font-display);font-weight:700;font-size:{U(2.1)};color:#fff">{OFFICES}</div>'
            f'<div style="margin-top:{U(.6)};font-family:var(--font-body);font-weight:600;font-size:{U(1.7)};color:{PALE}">{NOTAFF}</div></div></div>'
            f'{route(0, 0, Wu, 100, d, 0.45, "#fff", start=(104, 69), end=(76.5, 93, 220, 3.6))}'
            f'</div></div>')

def step_repeat(W, H, b):
    """step-and-repeat logo wall 3000 x 2400 mm: staggered logos on white, whole logos only inside the trim box"""
    lw, g, pitch = 520.0, 240.0, 380.0
    lh = lw * LOGO_AR
    rows = ""
    n = 6
    y0 = b + (H - ((n - 1) * pitch + lh)) / 2
    for r in range(n):
        cnt = 4 if r % 2 == 0 else 3
        total = 4 * lw + 3 * g
        x0 = b + (W - total) / 2 + (0 if r % 2 == 0 else (lw + g) / 2)
        for i in range(cnt):
            rows += f'<div style="position:absolute;left:{x0 + i*(lw+g):.1f}mm;top:{y0 + r*pitch:.1f}mm;width:{lw}mm">{inline_svg("logo-h.svg", f"{lw}mm", f"{lh:.1f}mm")}</div>'
    return f'<div style="position:absolute;inset:0;background:#fff;overflow:hidden">{rows}</div>'

def banner_port_campaign(W, H, b):
    """CAMPAIGN VARIANT - BIR CAS roll-up: same system, the flight path rises along the edge and ends at '5 Days*'."""
    u = W / 100.0
    Hu = H / u
    bu = b / u
    mx = 8
    Wf = 100 + 2 * bu
    over = f"{-bu:.2f},112 {100+bu:.2f},112 {100+bu:.2f},{Hu+bu:.2f} {-bu:.2f},{Hu+bu:.2f}"
    d = "M84,174 C97,168 98,146 96,116 C94,90 95.6,60 95,40"
    return (f'<div style="--u:{u:.5f}mm;position:absolute;inset:0;background:#fff;overflow:hidden">'
            f'<div style="position:absolute;left:0;right:0;top:{U(bu+112)};bottom:0;background:{BLUE}"></div>'
            f'<div style="position:absolute;left:0;right:0;top:0;height:{U(bu+112)};background:linear-gradient(180deg,#FFFFFF 0%,{WASH} 100%)"></div>'
            f'<div style="position:absolute;left:{U(bu)};top:{U(bu)};width:{U(100)};height:{U(112)};overflow:visible">{grid_svg(BLUE, .07, 100, 112, 7, "cp")}</div>'
            f'<div style="position:absolute;left:{U(bu)};top:{U(bu)};width:{U(100)};height:{U(Hu)}">'
            f'<div style="position:absolute;left:{U(mx)};top:{U(8)}">{inline_svg("logo-h.svg", U(46), U(46*176/1275))}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(30)};width:{U(100-2*mx)}">'
            f'<div style="font-family:var(--font-display);font-weight:800;color:{BLUE};font-size:{U(23)};line-height:{U(22)};letter-spacing:-.025em;white-space:nowrap">5 Days*</div>'
            f'<div style="margin-top:{U(4.8)};font-family:var(--font-display);font-weight:800;color:{INK};font-size:{U(10.2)};line-height:{U(11)};letter-spacing:-.02em;white-space:nowrap">BIR CAS Set-Up</div>'
            f'<div style="margin-top:{U(5)};font-family:var(--font-body);font-weight:500;color:{INK};font-size:{U(4.7)};line-height:1.38">{SUBLINE}</div>'
            f'</div>'
            f'{fold(50, 124, 54, -8, "blue")}'
            f'{route(0, 0, 100, Hu, d, 0.7, "#fff", over=(BLUE, "-20,-5 120,-5 120,112 -20,112"), start=(84, 174), end=(95, 37, -50, 3.6))}'
            f'<div style="position:absolute;left:{U(mx)};top:{U(121)}">{pill(CTA, 4.4, "#fff", BLUE, 4.4, 11)}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(142)}">{qr_card(30)}</div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(176)}"><div style="font-family:var(--font-display);font-weight:700;font-size:{U(2.4)};letter-spacing:.24em;text-transform:uppercase;color:{PALE}">Scan to visit</div>'
            f'<div style="margin-top:{U(1)};font-family:var(--font-display);font-weight:800;font-size:{U(4.6)};color:#fff;letter-spacing:.01em;line-height:1">technext.asia</div></div>'
            f'<div style="position:absolute;left:{U(mx)};top:{U(198)};width:{U(100-2*mx)};border-top:{U(0.25)} solid rgba(255,255,255,.35);padding-top:{U(3)}">'
            f'<div style="font-family:var(--font-display);font-weight:700;color:#fff;font-size:{U(3.3)};letter-spacing:.01em">{OFFICES}</div>'
            f'<div style="margin-top:{U(1.6)};font-family:var(--font-body);font-weight:500;color:{PALE};font-size:{U(2.5)};line-height:1.4">{FOOTNOTE}</div>'
            f'<div style="margin-top:{U(.8)};font-family:var(--font-body);font-weight:600;color:{PALE};font-size:{U(2.5)};line-height:1.4">{DISCLAIMER}</div>'
            f'</div></div></div>')

BANNERS = {
    # key: (file no, name, preview img name, W mm, H mm, bleed mm, builder, margin around the trim box for crop marks)
    "rollup": ("06", "banner-rollup-80x200cm-brand", "banner-rollup-80x200cm", 800.0, 2000.0, 10.0, brand_port, 24.0),
    "tarp": ("07", "banner-tarpaulin-6x3ft-brand", "banner-tarpaulin-6x3ft", 1828.8, 914.4, 10.0, banner_tarp, 40.0),
    "a3": ("08", "banner-table-top-a3-brand", "banner-table-top-a3", 420.0, 297.0, 3.0, banner_a3, 12.0),
    "booth": ("09", "banner-booth-wall-3x2.4m-brand", "banner-booth-wall", 3000.0, 2400.0, 20.0, brand_booth, 50.0),
    "stepwall": ("09", "banner-booth-wall-3x2.4m-step-and-repeat", "banner-booth-step-repeat", 3000.0, 2400.0, 20.0, step_repeat, 50.0),
    "campaign": ("10", "banner-rollup-80x200cm-campaign-bir-cas", "banner-rollup-campaign-bir-cas", 800.0, 2000.0, 10.0, banner_port_campaign, 24.0),
}
PROOF_DPI = {"rollup": 30, "tarp": 30, "a3": 300, "booth": 20, "stepwall": 20, "campaign": 30}
PREVIEW_DPI = {"rollup": 20, "tarp": 16, "a3": 110, "booth": 9, "stepwall": 9, "campaign": 20}

def build_banners(keys=None):
    for key, (n, name, img, W, H, b, fn, mg) in BANNERS.items():
        if keys and key not in keys: continue
        tag = f"{n}-{name}"
        art = (lambda bb, fn=fn, W=W, H=H: fn(W, H, bb))
        big = W >= 1000
        p, bl = build_print(tag, [art], W, H, "", bleed=b, margin=mg, mk=dict(gap=b + 3.0, ln=25.0, wd=0.5) if big else dict(gap=b + 3.0, ln=5.0 if H < 400 else 8.0, wd=0.15))
        pn = FILES / f"{n}-technext-{name}-print-bleed-marks-1to1.pdf"
        shutil.copyfile(p, pn)
        expect(pn, W + 2 * mg, H + 2 * mg, 1)
        dpi = PROOF_DPI[key]
        pdf_png(bl, FILES / f"{n}-technext-{name}-proof-{dpi}dpi.png", dpi, 0)
        pdf_png(bl, IMG / f"{img}.png", PREVIEW_DPI[key], 0, clip_mm=(b, b, b + W, b + H))
    save_expect()

def cmd_banners():
    build_banners()

# ------------------------------------------------------------------ sticker sheet (50 mm round, 15 designs, no mascot)
STK_D, STK_BL = 50.0, 1.5
STK_GRID = [(48 + 57 * c, 33 + 55 * r) for r in range(5) for c in range(3)]

def sticker_disc(cx, cy, r, inner):
    return (f'<div style="position:absolute;left:{cx-r}mm;top:{cy-r}mm;width:{2*r}mm;height:{2*r}mm;border-radius:50%;overflow:hidden">{inner}</div>')

def stk_fold(ground, size=58, left=-4, top=-2, rot=-8):
    t = FOLD_TONES[ground]
    polys = "".join(f'<polygon points="{p}" fill="{t[i]}" stroke="{t[i]}" stroke-width=".4"/>' for i, p in enumerate(FOLD_PTS))
    return f'<svg style="position:absolute;left:{left}mm;top:{top}mm;width:{size}mm;height:{size}mm;transform:rotate({rot}deg);overflow:visible" viewBox="0 0 100 100">{polys}</svg>'

def stk_text(txt, fs, col, top, w=50, weight=800, ls=".0em", lh=1.12):
    return f'<div style="position:absolute;left:0;top:{top}mm;width:{w}mm;text-align:center;font:{weight} {fs}mm/{lh} var(--font-display);letter-spacing:{ls};color:{col}">{txt}</div>'

def stk_logo(white, w=34):
    return f'<div style="position:absolute;left:50%;top:50%;margin:-{w*LOGO_AR/2:.2f}mm 0 0 -{w/2}mm">{inline_svg("logo-h-white.svg" if white else "logo-h.svg", f"{w}mm", f"{w*LOGO_AR:.2f}mm")}</div>'

def stk_ring(col, dash=True, w=0.5):
    da = ' stroke-dasharray="1.6 2.4"' if dash else ""
    return f'<svg style="position:absolute;left:0;top:0;width:50mm;height:50mm" viewBox="0 0 50 50"><circle cx="25" cy="25" r="21.5" fill="none" stroke="{col}" stroke-width="{w}" stroke-linecap="round"{da}/></svg>'

def stk_bg(c): return f'<div style="position:absolute;inset:0;background:{c}"></div>'
def stk_edge(c, w=0.9): return f'<div style="position:absolute;left:0;top:0;width:50mm;height:50mm;border-radius:50%;border:{w}mm solid {c};box-sizing:border-box"></div>'

def stk_designs():
    BL, DP, WH = BLUE, DEEP, "#fff"
    lines = f'We advise first,<br>then deliver the<br>whole solution.'
    return [
        stk_bg(BL) + stk_logo(True, 36),                                                                         # 0 logo round, blue
        stk_bg(WH) + stk_edge(BL) + stk_logo(False, 34),                                                         # 1 logo round, white
        stk_bg(WH) + stk_edge(BL, 0.9) + stk_fold("white", 46, 2, 5),                                          # 2 paper fold plane on white
        stk_bg(BL) + stk_fold("blue", 46, 2, 5),                                                               # 3 paper fold plane on blue
        stk_bg(BL) + stk_ring("#fff") + f'<svg style="position:absolute;left:0;top:0;width:50mm;height:50mm" viewBox="0 0 50 50">{pmark(25+21.5*0.5, 25-21.5*0.866, 6, 30, "#fff")}</svg>' + stk_text("technext.asia", 5.2, WH, 21.2),   # 4 flight-path circle badge
        stk_bg(DP) + stk_text(lines, 5.1, WH, 12.6, ls="-.01em", lh=1.1),                                        # 5 brand line deep
        stk_bg(WH) + stk_edge(BL) + stk_text('We advise first,<br>then deliver the<br><span style="color:#3167CA">whole solution.</span>', 5.1, INK, 12.6, ls="-.01em", lh=1.1),   # 6 brand line white
        stk_bg(BL) + f'<div style="position:absolute;left:5mm;top:17mm;width:40mm;height:16mm;border-radius:8mm;background:#fff"></div>' + stk_text("We advise first", 4.6, BL, 21.6, 50),   # 7 We advise first pill
        stk_bg(BL) + stk_text("technext.asia", 6.2, WH, 20.4),                                                   # 8 url blue
        stk_bg(WH) + stk_edge(BL) + stk_text("technext.asia", 6.2, BL, 20.4),                                    # 9 url white
        stk_bg(DP) + stk_logo(True, 36),                                                                         # 10 logo deep
        stk_bg(WH) + stk_edge(BL) + stk_ring(BL, True, .6) + f'<svg style="position:absolute;left:0;top:0;width:50mm;height:50mm" viewBox="0 0 50 50">{pmark(25+21.5*0.5, 25+21.5*0.866, 6, 150, BL)}</svg>' + stk_logo(False, 26),   # 11 flight ring + logo
        stk_bg(WASH) + stk_edge(BL) + stk_logo(False, 34),                                                       # 12 logo on wash
        stk_bg(BL) + stk_fold("blue", 84, -6, -22, -8),                                                          # 13 giant fold, cropped
        stk_bg(BL) + stk_edge(WH, 0.9) + '<div style="position:absolute;left:6mm;top:17mm;width:38mm;height:16mm;border-radius:8mm;background:#fff"></div>' + stk_text("We advise first", 4.2, BL, 21.9, 50),   # 14 pill with ring
    ]

def stickers_art(bleed, cut=False):
    b = bleed
    if cut:
        items = "".join(f'<div style="position:absolute;left:{b+x-STK_D/2}mm;top:{b+y-STK_D/2}mm;width:{STK_D}mm;height:{STK_D}mm;border-radius:50%;border:0.25mm solid #E6007E;box-sizing:border-box"></div>' for x, y in STK_GRID)
        lab = f'<div style="position:absolute;left:{b+8}mm;top:{b+286}mm;font:600 2.6mm Inter;color:#E6007E">Cut path: 50 mm circles, magenta line, kiss-cut (name the layer CutContour). Do not print this page.</div>'
        return f'<div style="position:absolute;inset:0;background:#fff">{items}{lab}</div>'
    R = STK_D / 2 + STK_BL
    out = ""
    ds = stk_designs()
    for i, (x, y) in enumerate(STK_GRID):
        cx, cy = b + x, b + y
        bg = ds[i]
        # 1.5 mm colour bleed: the artwork box is 50 mm; the bleed ring repeats the edge colour of the design
        edge = {0: BLUE, 1: "#fff", 2: "#fff", 3: BLUE, 4: BLUE, 5: DEEP, 6: "#fff", 7: BLUE, 8: BLUE, 9: "#fff", 10: DEEP, 11: "#fff", 12: WASH, 13: BLUE, 14: BLUE}[i]
        out += sticker_disc(cx, cy, R, f'<div style="position:absolute;inset:0;background:{edge}"></div><div style="position:absolute;left:{STK_BL}mm;top:{STK_BL}mm;width:{STK_D}mm;height:{STK_D}mm;overflow:hidden;border-radius:50%">{bg}</div>')
    return f'<div style="position:absolute;inset:0;background:#fff">{out}</div>'

def build_stickers():
    arts = [lambda b: stickers_art(b), lambda b: stickers_art(b, cut=True)]
    p, bl = build_print("13-stickers", arts, 210, 297, "", bleed=3.0, margin=12.0, mk=dict(gap=3.0, ln=5.0, wd=0.15))
    nm = "13-technext-sticker-sheet-logo-and-brand-a4-print-bleed-marks.pdf"
    shutil.copyfile(p, FILES / nm); expect(FILES / nm, 210 + 24, 297 + 24, 2)
    pdf_png(bl, FILES / "13-technext-sticker-sheet-logo-and-brand-a4-300dpi.png", 300, 0)
    pdf_png(bl, IMG / "stickers-sheet.png", 100, 0, clip_mm=(3, 3, 213, 300))
    save_expect()

# ------------------------------------------------------------------ A4 brand one-pager flyer
def flyer_art(b):
    """A4 210 x 297 mm, units = mm (--u:1mm); trim box starts at (b,b). Services are listed ONCE (the three columns). Paper fold corner + a flight path from the plane to the URL."""
    f = 16.2
    cols = [("Business systems", "One connected system for sales, accounting and day-to-day operations."),
            ("BIR compliance", "BIR CAS and e-invoicing (EIS), led by a BIR Compliance Expert."),
            ("AI automation", "AI that takes repetitive work off your team&rsquo;s desk.")]
    colhtml = "".join(
        f'<div style="width:55mm"><div style="font-family:var(--font-display);font-weight:800;font-size:6.2mm;color:{BLUE};line-height:1.2">{t}</div>'
        f'<div style="margin-top:1.8mm;font-family:var(--font-body);font-weight:500;font-size:4.1mm;line-height:1.5;color:#4C4C63">{d}</div></div>' for t, d in cols)
    d = "M175.5,186 C170,198 128,197 113,170"
    return (f'<div style="--u:1mm;position:absolute;inset:0;background:#fff;overflow:hidden">'
            f'<div style="position:absolute;left:0;top:0;width:100%;height:{b+204}mm;background:{BLUE};overflow:hidden">'
            f'{grid_svg("#fff", .07, 230, b+204, 7, "fl")}</div>'
            f'<div style="position:absolute;left:{b}mm;top:{b}mm;width:210mm;height:297mm">'
            f'<div style="position:absolute;left:16mm;top:15mm">{inline_svg("logo-h-white.svg", "54mm", f"{54*LOGO_AR:.2f}mm")}</div>'
            f'<div style="position:absolute;left:16mm;top:34mm">{brand_head(("#fff", "#BCD3FA"), f)}</div>'
            f'{fold(112, 80, 104, -8, "blue")}'
            f'<div style="position:absolute;left:16mm;top:128mm">{pill(CTA_BRAND, 4.2, "#fff", BLUE, 5, 10.5)}</div>'
            f'<div style="position:absolute;left:16mm;top:146mm;display:flex;align-items:center;gap:6mm">{qr_card(25)}'
            f'<div><div style="font-family:var(--font-display);font-weight:800;font-size:6.4mm;color:#fff;line-height:1">technext.asia</div>'
            f'<div style="margin-top:1.4mm;font-family:var(--font-display);font-weight:600;font-size:3.5mm;color:{PALE}">hello@technext.asia</div></div></div>'
            f'{route(0, 0, 210, 297, d, 0.9, "#fff", start=(175.5, 186), end=(111, 168, -75, 7))}'
            f'<div style="position:absolute;left:16mm;top:228mm;display:flex;gap:6.5mm">{colhtml}</div>'
            f'<div style="position:absolute;left:16mm;right:16mm;top:281mm;border-top:0.25mm solid {PALE};padding-top:2mm;font-family:var(--font-body);font-size:2.5mm;line-height:1.45;color:#4C4C63">'
            f'<b style="font-family:var(--font-display);color:{DEEP}">{OFFICES}</b> &middot; TECHNEXT PTE. LTD. (UEN 202699888G), 261 Waterloo Street, #03-36, Waterloo Centre, Singapore 180261. {NOTAFF}</div>'
            f'</div></div>')

def build_flyer():
    p, bl = build_print("12-flyer", [flyer_art], 210, 297, "", bleed=3.0, margin=12.0, mk=dict(gap=3.0, ln=5.0, wd=0.15))
    nm = "12-technext-flyer-a4-brand-print-bleed-marks.pdf"
    shutil.copyfile(p, FILES / nm); expect(FILES / nm, 234, 321, 1)
    pdf_png(bl, FILES / "12-technext-flyer-a4-brand-300dpi.png", 300, 0)
    pdf_png(bl, IMG / "flyer-a4.png", 110, 0, clip_mm=(3, 3, 213, 300))
    save_expect()

# ------------------------------------------------------------------ A4 letterhead (print PDF)
def letterhead_art(b):
    return (f'<div style="--u:1mm;position:absolute;inset:0;background:#fff;overflow:hidden">'
            f'<div style="position:absolute;left:{b}mm;top:{b}mm;width:210mm;height:297mm">'
            f'<div style="position:absolute;left:20mm;top:15mm">{inline_svg("logo-h.svg", "52mm", f"{52*LOGO_AR:.2f}mm")}</div>'
            f'<div style="position:absolute;right:20mm;top:14.5mm;text-align:right;font-family:var(--font-body);font-size:2.7mm;line-height:1.55;color:#4C4C63">'
            f'<div><b style="font-family:var(--font-display);color:{INK};letter-spacing:.02em">SINGAPORE HQ</b> &nbsp;261 Waterloo Street, #03-36, Waterloo Centre, Singapore 180261</div>'
            f'<div><b style="font-family:var(--font-display);color:{INK};letter-spacing:.02em">TAGUIG CITY</b> &nbsp;Level 9, IP Center, Taguig City, Metro Manila 1634, Philippines</div>'
            f'<div><b style="font-family:var(--font-display);color:{INK};letter-spacing:.02em">HO CHI MINH CITY</b> &nbsp;Vietnam</div>'
            f'<div style="color:{BLUE};font-weight:700">hello@technext.asia &nbsp;|&nbsp; technext.asia</div></div>'
            f'<div style="position:absolute;left:20mm;right:20mm;top:34mm;height:0.5mm;background:{BLUE}"></div>'
            f'<div style="position:absolute;left:20mm;right:20mm;top:279mm;border-top:0.2mm solid {PALE}"></div>'
            f'<div style="position:absolute;left:20mm;top:278.2mm;width:14mm;height:1.1mm;background:{BLUE}"></div>'
            f'<div style="position:absolute;left:20mm;top:282.2mm;font-family:var(--font-body);font-size:2.4mm;color:#4C4C63"><b style="font-family:var(--font-display);color:{INK}">TECHNEXT PTE. LTD.</b> &nbsp;UEN 202699888G &nbsp;&middot;&nbsp; 261 Waterloo Street, #03-36, Waterloo Centre, Singapore 180261</div>'
            f'<div style="position:absolute;left:20mm;top:287mm;font-family:var(--font-display);font-weight:600;font-size:2.4mm;color:{BLUE}">We advise first, then deliver the whole solution.</div>'
            f'<div style="position:absolute;right:20mm;top:282.2mm;font-family:var(--font-display);font-weight:700;font-size:2.7mm;color:{BLUE}">technext.asia</div>'
            f'</div></div>')

def build_letterhead():
    p, bl = build_print("11-letterhead", [letterhead_art], 210, 297, "", bleed=3.0, margin=12.0, mk=dict(gap=3.0, ln=5.0, wd=0.15))
    nm = "11-technext-letterhead-a4-print-bleed-marks.pdf"
    shutil.copyfile(p, FILES / nm); expect(FILES / nm, 234, 321, 1)
    pdf_png(bl, FILES / "11-technext-letterhead-a4-300dpi.png", 300, 0)
    pdf_png(bl, IMG / "letterhead-a4.png", 110, 0, clip_mm=(3, 3, 213, 300))
    save_expect()

def cmd_items():
    build_stickers(); build_flyer(); build_letterhead()


# ------------------------------------------------------------------ page, check, publish
def kb(path):
    s = Path(path).stat().st_size
    return f"{s/1024/1024:.1f} MB" if s > 1024 * 1024 else f"{max(1, round(s/1024))} KB"

def dl(fn, label, kind):
    return (fn, label, kind)

PAGE_CSS = """
:root{--blue:#3167CA;--blue-700:#1E4691;--blue-300:#6FA0F5;--blue-100:#DDE7F8;--blue-050:#EAF0FB;--ink:#1F1F3D;--body:#4C4C63;--muted:#5A5F78;--line:#E3E7F0;--bg:#F6F8FC;--paper:#fff;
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
.btn.pdf{background:var(--blue);color:#fff;box-shadow:0 10px 22px -12px rgba(49,103,202,.6)}.btn.pdf small{color:#fff}.btn.pdf:hover{background:var(--blue-700)}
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

BRAND_NOTE = "Brand-first: the TechNext logo, the brand line and the paper-plane system lead; BIR CAS and 5 Days* appear only on the campaign variant."

def items():
    COL = "Brand Blue #3167CA (RGB). Printer: match to a hard proof; we approve the proof before the run."
    fam = "Stationery", "Uniform and merch", "Events and signage", "Flyer", "Campaign variants"
    return [
 dict(fam=fam[0], id="business-card", n="01", title="Business card", lead="3.5 x 2 in (PH standard), front and back. The back carries the brand line.",
  imgs=[("business-card-front.png", "Business card front", 440), ("business-card-back.png", "Business card back", 440)],
  spec=[("Size", "3.5 x 2 in (88.9 x 50.8 mm), landscape, 2 sides"), ("Bleed", "3 mm each side (print PDF page = 94.9 x 56.8 mm of artwork plus crop marks)"),
        ("Safe margin", "4 mm inside the trim line"), ("Brand line (back)", "We advise first, then deliver the whole solution. (2 lines, sentence case)"), ("Colours", COL),
        ("Material / finish", "350 gsm uncoated or matt-laminated card. Optional soft-touch matt. No foil or spot UV needed."),
        ("Files", "Print PDF (2 pages), front PNG and back PNG at 300 dpi with bleed")],
  groups=[(None, [dl("01-technext-business-card-front-back-print.pdf", "Print PDF, front + back", "PDF"), dl("01-technext-business-card-front-300dpi.png", "Front PNG, 300 dpi", "PNG"), dl("01-technext-business-card-back-300dpi.png", "Back PNG, 300 dpi", "PNG")])],
  note='These files show a blank template (Name Surname / Position / +63 900 000 0000 / name@technext.asia). To print a real card, <a href="../business-cards/#business">personalise it in the generator</a> and send that PDF instead. The template QR saves the TechNext company contact.'),
 dict(fam=fam[0], id="id-card", n="02", title="ID card", lead="CR80 portrait, front and back, template version of the ID generator design.",
  imgs=[("id-card-front.png", "ID card front (dashed slot guide is preview only)", 250), ("id-card-back.png", "ID card back", 250)],
  spec=[("Size", "CR80 54 x 85.6 mm, portrait, 2 sides"), ("Bleed", "3 mm each side (print PDF page = 60 x 91.6 mm of artwork plus crop marks)"),
        ("Safe margin", "4 mm inside the trim line"), ("Brand line (back)", "We advise first, then deliver the whole solution."),
        ("Colours", COL),
        ("Material / finish", "PVC CR80 card, 0.76 mm, gloss or matt laminate, lanyard slot punched at the top centre (slot position per the printer's template)."),
        ("Files", "Print PDF (2 pages), front PNG and back PNG at 300 dpi with bleed")],
  groups=[(None, [dl("02-technext-id-card-front-back-print.pdf", "Print PDF, front + back", "PDF"), dl("02-technext-id-card-front-300dpi.png", "Front PNG, 300 dpi", "PNG"), dl("02-technext-id-card-back-300dpi.png", "Back PNG, 300 dpi", "PNG")])],
  note='The lanyard slot guide appears in the preview only and is not in any print file. The photo box, name, position, ID number and barcode are placeholders: <a href="../business-cards/#id">personalise each card in the generator</a>.'),
 dict(fam=fam[0], id="letterhead", n="11", title="Letterhead A4", lead="Pre-printed A4 letterhead with the three offices, company details and the brand line.",
  imgs=[("letterhead-a4.png", "Letterhead A4", 420)],
  spec=[("Size", "A4 210 x 297 mm, portrait, 1 side"), ("Bleed", "3 mm each side (print PDF page = 234 x 321 mm with crop marks)"),
        ("Safe margin", "20 mm left and right; header and footer sit inside it. Leave the area between header rule and footer free for text."),
        ("Contents", "Horizontal logo, Singapore HQ, Taguig City and Ho Chi Minh City, hello@technext.asia, technext.asia, TECHNEXT PTE. LTD. (UEN 202699888G) and the brand line."),
        ("Colours", COL), ("Material / finish", "100 to 120 gsm uncoated paper, offset or digital. Printed one side."),
        ("Files", "Print PDF with bleed and crop marks, PNG at 300 dpi with bleed")],
  groups=[(None, [dl("11-technext-letterhead-a4-print-bleed-marks.pdf", "Print PDF", "PDF"), dl("11-technext-letterhead-a4-300dpi.png", "PNG, 300 dpi", "PNG")])],
  note='For letters written on screen use the Word version in the <a href="../">branding kit</a> (Word keeps the address block, but it still shows the older contact line until it is updated there).'),
 dict(fam=fam[1], id="jacket", n="04", title="Black jacket", lead="A simple black zip-up jacket with the horizontal logo embroidered on the left chest, front only. The back is blank.",
  imgs=[("jacket-mockup.png", "Black jacket, front and back (back is blank)", 760), ("jacket-placement.png", "Placement diagram, front only, with measurements", 900)],
  spec=[("Main logo", "Horizontal logo, white thread, left chest, 75 mm wide x 10.4 mm high (alternative 90 mm x 12.4 mm). Front only, no back print."),
        ("Placement", "Top edge 140 mm below the shoulder-neck point (HPS), centre 100 mm from centre front on the wearer's left. Indicative for size M: supplier to confirm on the garment."),
        ("Back and sleeves", "Blank: no embroidery or print on the back, sleeves, collar or cuffs."),
        ("Artwork", "Solid single colour, no gradients, no outlines to digitise. Thinnest strokes of the light 'Tech' lettering measure about 1.1 mm at 75 mm and 1.3 mm at 90 mm wide; use 90 mm if the embroiderer needs more."),
        ("Colours", "White thread on a black jacket. Embroiderer to match the nearest thread to white."),
        ("Material / finish", "Plain black zip-up jacket with rib hem and cuffs. Embroidery with cutaway backing; stitch file (DST/PES) to be digitised by the embroiderer from the vector and approved on a sample."),
        ("Files", "SVG (white) and PDF (black linework) for 75 mm and 90 mm, mock-up PNG, placement diagram PDF")],
  groups=[('Main logo, 75 mm', [dl("04-technext-jacket-logo-75mm-vector.pdf", "Vector PDF", "PDF"), dl("04-technext-jacket-logo-75mm-white-thread.svg", "SVG, white", "SVG")]),
        ('Alternative logo, 90 mm', [dl("04-technext-jacket-logo-90mm-vector.pdf", "Vector PDF", "PDF"), dl("04-technext-jacket-logo-90mm-white-thread.svg", "SVG, white", "SVG")]),
        ('Diagram & mock-up', [dl("04-technext-jacket-placement-diagram.pdf", "Placement diagram, A4 PDF", "PDF"), dl("04-technext-jacket-mockup.png", "Mock-up PNG", "PNG")])],
  note="The PDFs are drawn in black so they can be seen on a white page; the thread colour is white. The SVGs are white on transparent. Vector artwork is not a stitch file."),
 dict(fam=fam[1], id="tshirt", n="05", title="T-shirt", lead="Front left chest logo only, in three colourways. The back is blank: no print.",
  imgs=[("tshirt-mockup-white.png", "White T-shirt: blue logo, front and back (back is blank)", 760), ("tshirt-mockup-black.png", "Black T-shirt: white logo, front and back (back is blank)", 760), ("tshirt-mockup-blue.png", "Blue T-shirt: white logo, front and back (back is blank)", 760), ("tshirt-placement.png", "Placement diagram, front only, with measurements", 900)],
  spec=[("Front", "Left chest horizontal logo, 90 mm x 12.4 mm, one flat colour. Top edge 90 mm below the shoulder-neck point (HPS), centre 100 mm from centre front on the wearer's left."),
        ("Back", "Blank. No print on the back, sleeves or collar."),
        ("Colourways", "White shirt: blue logo #3167CA. Black shirt: white logo. Blue shirt #3167CA: white logo."),
        ("Colours", COL),
        ("Method", "Silkscreen or DTF, single flat colour (use a white underbase for the white logo on the blue shirt)."),
        ("Material", "Cotton or cotton-poly crew-neck T-shirt, adult size run, placement shown for size M."),
        ("Files", "Chest logo in blue and white (PDF, SVG, 300 dpi transparent PNG), mock-ups, placement diagram")],
  groups=[('Chest logo', [dl("05-technext-tshirt-chest-logo-90mm-blue-print.pdf", "Blue, PDF", "PDF"), dl("05-technext-tshirt-chest-logo-90mm-blue-print.svg", "Blue, SVG", "SVG"), dl("05-technext-tshirt-chest-logo-90mm-blue-print-300dpi.png", "Blue, PNG", "PNG"), dl("05-technext-tshirt-chest-logo-90mm-white-print.pdf", "White, PDF", "PDF"), dl("05-technext-tshirt-chest-logo-90mm-white-print.svg", "White, SVG", "SVG"), dl("05-technext-tshirt-chest-logo-90mm-white-print-300dpi.png", "White, PNG", "PNG")]),
        ('Diagram & mock-ups', [dl("05-technext-tshirt-placement-diagram.pdf", "Placement diagram, A4 PDF", "PDF"), dl("05-technext-tshirt-mockup-white-shirt.png", "Mock-up, white shirt", "PNG"), dl("05-technext-tshirt-mockup-black-shirt.png", "Mock-up, black shirt", "PNG"), dl("05-technext-tshirt-mockup-blue-shirt.png", "Mock-up, blue shirt", "PNG")])],
  note="Mock-ups are drawings for approval only. Use the white logo file on black and blue shirts, the blue logo file on the white shirt."),
 dict(fam=fam[1], id="lanyard", n="03", title="ID lace (lanyard)", lead="20 mm x 900 mm sublimation strip, two colourways. Brand only.",
  imgs=[("lanyard-mockup.png", "Worn lanyard mock-up, blue and white colourways", 900), ("lanyard-flat-blue.png", "Blue flat artwork, first 300 mm of 900 mm", 900), ("lanyard-flat-white.png", "White flat artwork, first 300 mm of 900 mm", 900)],
  spec=[("Size", "20 mm wide x 900 mm flat length (about 450 mm drop when joined)"), ("Bleed", "3 mm on all sides in the print PDF; flat 1:1 PDF is the exact 900 x 20 mm trim"),
        ("Safe margin", "2 mm top and bottom; pattern repeats every 90 mm, 10 repeats, join seam falls between repeats"),
        ("Pattern", "Horizontal logo and technext.asia, repeated, joined by a dashed flight path"),
        ("Colours", COL), ("Colourways", "Blue: background #3167CA, white logo and text. White: #FFFFFF, logo and text #3167CA. Flat colours, no gradients. Sublimation shifts colour, so approve a colour proof first."),
        ("Material / finish", "Polyester, dye-sublimation print, 20 mm flat. Fittings (swivel hook, breakaway safety clip) per supplier."),
        ("Files", "Print PDF, flat 1:1 PDF, outlined SVG and 300 dpi PNG for each colourway")],
  groups=[('Blue lanyard', [dl("03-technext-lanyard-blue-900x20-print.pdf", "Print PDF, bleed + crop marks", "PDF"), dl("03-technext-lanyard-blue-900x20-flat-1to1.pdf", "Flat artwork PDF, 1:1", "PDF"), dl("03-technext-lanyard-blue-900x20-flat-1to1.svg", "SVG, text outlined", "SVG"), dl("03-technext-lanyard-blue-900x20-300dpi-bleed.png", "PNG, 300 dpi", "PNG")]),
        ('White lanyard', [dl("03-technext-lanyard-white-900x20-print.pdf", "Print PDF, bleed + crop marks", "PDF"), dl("03-technext-lanyard-white-900x20-flat-1to1.pdf", "Flat artwork PDF, 1:1", "PDF"), dl("03-technext-lanyard-white-900x20-flat-1to1.svg", "SVG, text outlined", "SVG"), dl("03-technext-lanyard-white-900x20-300dpi-bleed.png", "PNG, 300 dpi", "PNG")])],
  note="The mock-up is a drawing for approval only. The logo is a flat one-colour version so colours stay exact on polyester."),
 dict(fam=fam[1], id="stickers", n="13", title="Sticker sheet", lead="Fifteen 50 mm round stickers on one A4 sheet: logo, paper-fold plane, flight-path badge and the brand line.",
  imgs=[("stickers-sheet.png", "A4 sticker sheet: 15 round stickers, logo, paper plane, flight path and brand line", 420)],
  spec=[("Sheet", "A4 210 x 297 mm, 15 round stickers of 50 mm (3 columns x 5 rows)"), ("Bleed", "1.5 mm colour bleed around every sticker; sheet bleed 3 mm (print PDF page = 234 x 321 mm with crop marks)"),
        ("Die-cut", "Page 2 of the PDF is the cut path: 50 mm circles drawn as a magenta line (name the layer CutContour at your printer). Kiss-cut on a sheet, or cut as single stickers."),
        ("Designs", "Logo (blue, white, deep blue and wash grounds), the folded paper plane, a flight-path circle badge, the brand line, We advise first, and technext.asia. Flat brand colours only."),
        ("Colours", COL), ("Material / finish", "Vinyl or paper sticker stock, matt or gloss laminate, white backing."),
        ("Files", "Print PDF (page 1 artwork, page 2 cut path), artwork PNG at 300 dpi")],
  groups=[(None, [dl("13-technext-sticker-sheet-logo-and-brand-a4-print-bleed-marks.pdf", "Print PDF, artwork + cut path", "PDF"), dl("13-technext-sticker-sheet-logo-and-brand-a4-300dpi.png", "Artwork PNG, 300 dpi", "PNG")])],
  note="Do not print page 2: it only carries the cut line."),
 dict(fam=fam[2], id="rollup", n="06", title="Roll-up banner, brand", lead="80 x 200 cm standee: the paper plane takes off from the blue base and its flight path rises from the call to action. Use this one by default.",
  imgs=[("banner-rollup-80x200cm.png", "Roll-up 80 x 200 cm, brand", 250)],
  spec=[("Size", "80 x 200 cm portrait. Bleed 10 mm. Safe margin 40 mm at the sides; nothing important in the bottom 200 mm (it sits inside the base)."),
        ("Message", "Logo, We advise first, then deliver the whole solution., Business systems / BIR compliance / AI automation, Talk to an Expert Adviser, technext.asia with QR, offices, TechNext is not affiliated with the BIR."),
        ("Artwork", "Paper-fold plane (three flat tones of Brand Blue) and a dashed flight path. All vector, so it prints sharp at any size."),
        ("Colours", COL), ("Material / finish", "Blockout PVC film, matt. Retractable base per supplier."),
        ("Scale", "Print PDF is full size, 1:1, with bleed and crop marks. The 30 dpi PNG is a proof only."),
        ("Files", "Print PDF 1:1 and a proof PNG")],
  groups=[(None, [dl("06-technext-banner-rollup-80x200cm-brand-print-bleed-marks-1to1.pdf", "Print PDF, 1:1", "PDF"), dl("06-technext-banner-rollup-80x200cm-brand-proof-30dpi.png", "Proof PNG", "PNG")])],
  note="The campaign version of this banner is under Campaign variants."),
 dict(fam=fam[2], id="tarpaulin", n="07", title="Tarpaulin 6 x 3 ft, brand", lead="Landscape tarpaulin: a flight path runs through the three services into a blue panel where the paper plane flies off the edge.",
  imgs=[("banner-tarpaulin-6x3ft.png", "Tarpaulin 6 x 3 ft, brand", 560)],
  spec=[("Size", "6 x 3 ft (1828.8 x 914.4 mm) landscape. Bleed 10 mm (printer norm for hemmed tarpaulin). Safe margin 60 mm from every edge (hem and eyelets)."),
        ("Message", "Same system as the roll-up: logo, brand line, three services as stops on the flight path, Talk to an Expert Adviser, technext.asia with QR, offices, not-affiliated line."),
        ("Artwork", "All vector: nothing to upscale."),
        ("Colours", COL), ("Material / finish", "13 oz (about 440 gsm) PVC tarpaulin, matt, hemmed with eyelets."),
        ("Files", "Print PDF 1:1 with bleed and crop marks, proof PNG")],
  groups=[(None, [dl("07-technext-banner-tarpaulin-6x3ft-brand-print-bleed-marks-1to1.pdf", "Print PDF, 1:1", "PDF"), dl("07-technext-banner-tarpaulin-6x3ft-brand-proof-30dpi.png", "Proof PNG", "PNG")])],
  note=""),
 dict(fam=fam[2], id="table-top", n="08", title="Table-top sign A3, brand", lead="A3 landscape sign for an acrylic stand or foam board: logo, brand line, flight path through the services, paper plane, QR.",
  imgs=[("banner-table-top-a3.png", "Table-top A3 sign, brand", 520)],
  spec=[("Size", "A3 landscape 420 x 297 mm. Bleed 3 mm. Safe margin 10 mm."),
        ("Colours", COL), ("Material / finish", "250 to 300 gsm matt board for an acrylic stand, or A3 foam board."),
        ("Files", "Print PDF 1:1 with bleed and crop marks, PNG at 300 dpi")],
  groups=[(None, [dl("08-technext-banner-table-top-a3-brand-print-bleed-marks-1to1.pdf", "Print PDF, 1:1", "PDF"), dl("08-technext-banner-table-top-a3-brand-proof-300dpi.png", "PNG, 300 dpi", "PNG")])],
  note=""),
 dict(fam=fam[2], id="booth", n="09", title="Booth back wall 3 x 2.4 m", lead="Event booth back wall (about 10 x 8 ft) with a giant paper-fold plane, and a plain step-and-repeat logo wall for photo backdrops.",
  imgs=[("banner-booth-wall.png", "Booth back wall 3 x 2.4 m, brand", 560), ("banner-booth-step-repeat.png", "Step-and-repeat logo wall 3 x 2.4 m", 560)],
  spec=[("Size", "3000 x 2400 mm landscape. Bleed 20 mm (fabric or vinyl wall printers usually ask for 20 to 50 mm: check theirs and we extend). Safe margin 100 mm."),
        ("Brand wall", "Logo, brand line, services as stops on a flight path, giant paper-fold plane cropped by the edge, Talk to an Expert Adviser, technext.asia with QR; a second flight path leads to the QR."),
        ("Artwork", "All vector: the plane and the type print sharp at wall size."),
        ("Step-and-repeat", "Logo repeated in a staggered grid, 520 mm wide each, pure vector, on white."),
        ("Colours", COL), ("Material / finish", "Fabric tension wall or matt vinyl on a frame. Photo backdrops: matt (non-reflective) finish."),
        ("Files", "Print PDF 1:1 with bleed and crop marks for each wall, proof PNGs at 20 dpi")],
  groups=[('Brand wall', [dl("09-technext-banner-booth-wall-3x2.4m-brand-print-bleed-marks-1to1.pdf", "Print PDF, 1:1", "PDF"), dl("09-technext-banner-booth-wall-3x2.4m-brand-proof-20dpi.png", "Proof PNG", "PNG")]),
        ('Step-and-repeat logo wall', [dl("09-technext-banner-booth-wall-3x2.4m-step-and-repeat-print-bleed-marks-1to1.pdf", "Print PDF, 1:1", "PDF"), dl("09-technext-banner-booth-wall-3x2.4m-step-and-repeat-proof-20dpi.png", "Proof PNG", "PNG")])],
  note=""),
 dict(fam=fam[3], id="flyer", n="12", title="Brand flyer A4", lead="One-page brand flyer: who we are, three services, the paper plane with a flight path to the web address, how to reach us.",
  imgs=[("flyer-a4.png", "Brand flyer A4", 420)],
  spec=[("Size", "A4 210 x 297 mm, portrait, 1 side (fits a DL fold, or print two on A3 and cut). Bleed 3 mm; print PDF page = 234 x 321 mm with crop marks."),
        ("Message", "Brand line, paper-fold plane, Talk to an Expert Adviser, technext.asia with QR and hello@technext.asia. Business systems / BIR compliance / AI automation are listed once, with one line each. Offices, not-affiliated line."),
        ("Colours", COL), ("Material / finish", "130 to 170 gsm silk or matt coated paper."),
        ("Files", "Print PDF with bleed and crop marks, PNG at 300 dpi")],
  groups=[(None, [dl("12-technext-flyer-a4-brand-print-bleed-marks.pdf", "Print PDF", "PDF"), dl("12-technext-flyer-a4-brand-300dpi.png", "PNG, 300 dpi", "PNG")])],
  note=""),
 dict(fam=fam[4], id="campaign", n="10", title="Roll-up banner, campaign variant: BIR CAS", lead="Campaign variant - BIR CAS. Use only while the 5 Days* BIR CAS Set-Up campaign runs; otherwise use the brand roll-up.",
  imgs=[("banner-rollup-campaign-bir-cas.png", "Roll-up 80 x 200 cm, campaign variant BIR CAS", 250)],
  spec=[("Size", "80 x 200 cm portrait. Bleed 10 mm. Safe margin 40 mm at the sides; nothing important in the bottom 200 mm."),
        ("Message", "5 Days* BIR CAS Set-Up. BIR CAS and E-Invoicing (EIS) set-up for business owners and finance teams. Talk to BIR Expert Adviser. technext.asia with QR, offices."),
        ("Footnote", "*5 Days is for standard technical deployments with clean, reconciled data ledgers. (copied from technext.asia, 1 Dec 2026) and: TechNext is not affiliated with the BIR."),
        ("Artwork", "Same system as the brand roll-up: paper-fold plane and a flight path that rises to 5 Days*. All vector."),
        ("Colours", COL), ("Material / finish", "Blockout PVC film, matt. Retractable base per supplier."),
        ("Files", "Print PDF 1:1 with bleed and crop marks, proof PNG")],
  groups=[(None, [dl("10-technext-banner-rollup-80x200cm-campaign-bir-cas-print-bleed-marks-1to1.pdf", "Print PDF, 1:1", "PDF"), dl("10-technext-banner-rollup-80x200cm-campaign-bir-cas-proof-30dpi.png", "Proof PNG", "PNG")])],
  note="Please do not change the footnote or the disclaimer wording."),
    ]

CHECKLIST = [
 "Say what you need: item, size, quantity, material and finish (use the spec table for each item), delivery city and date.",
 "Send the PDF files, not the PNGs. Small items carry 3 mm bleed and crop marks. Large format is 1:1 with the bleed stated on each item (10 mm roll-up and tarpaulin, 20 mm booth wall): tell us if your printer wants more.",
 "Colour: Brand Blue is #3167CA (RGB). Ask the printer to match it to a hard proof, and approve the proof before the run.",
 "Ask for a proof before the full run: a digital proof for cards, flyers and banners, a colour sample for lanyards and T-shirts, a stitched sample for embroidery.",
 "Embroidery: the supplier digitises a stitch file (DST or PES) from the vector, white thread, and sends a photo of the sample on a black jacket for approval.",
 "T-shirts and the jacket: the logo goes on the front left chest only. The back stays blank: no print, no large plane or URL lockup.",
 "Do not stretch, recolour or redraw the logo, and do not edit the campaign footnote or the 'not affiliated with the BIR' line.",
 "Cards with real names: personalise them in the generator first, then send that PDF.",
 "Ask for photos of the finished run before delivery, and send questions or approvals to hello@technext.asia.",
]

PAGE_CSS_EXTRA = """
.hero .brandlink{display:inline-flex;align-items:center;gap:8px;margin-top:18px;font-weight:600;font-size:14px;text-decoration:none;color:var(--blue-700);background:#fff;border:1px solid var(--line);border-radius:999px;padding:9px 16px}
.hero .brandlink:hover{border-color:var(--blue);background:var(--blue-050)}
.hero .usewhen{margin:18px 0 0;max-width:720px;font-size:15px;padding:14px 16px;background:#fff;border:1px solid var(--line);border-left:4px solid var(--blue);border-radius:10px}
.dlgs{display:grid;gap:16px;margin:0 0 4px}
.dlt{font-family:var(--font-display);font-weight:700;font-size:13px;letter-spacing:.04em;color:var(--ink);margin:0 0 8px}
h2.family{font-family:var(--font-display);font-weight:800;font-size:15px;letter-spacing:.16em;text-transform:uppercase;color:var(--blue-700);margin:46px 0 -14px;padding-top:6px}
.jump a.fam{background:var(--blue-050);border-color:var(--blue-100)}
"""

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
    its = items()
    secs = ""; last = None; jump = ""
    for fm in dict.fromkeys(i["fam"] for i in its):
        jump += f'<a class="fam" href="#fam-{fm.split()[0].lower()}">{fm}</a>'
    for it in its:
        if it["fam"] != last:
            secs += f'<h2 class="family" id="fam-{it["fam"].split()[0].lower()}">{it["fam"]}</h2>'
            last = it["fam"]
        figs = "".join(f'<figure><img src="img/{f}" alt="{a}" width="{w}" height="{round(w * Image.open(IMG / f).height / Image.open(IMG / f).width)}" loading="lazy"><figcaption>{a}</figcaption></figure>' for f, a, w in it["imgs"])
        rows = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in it["spec"])
        btns = ""
        for gt, ds in it["groups"]:
            primary = next(fn for fn, label, kind in ds if kind == "PDF")
            bb = ""
            for fn, label, kind in ds:
                assert (FILES / fn).exists(), fn
                bb += f'<a class="btn{" pdf" if fn == primary else ""}" href="files/{fn}" download>{DL_ICON}<span>{label}<small>{kind} &middot; {kb(FILES / fn)}</small></span></a>'
            btns += f'<div class="dlg">' + (f'<h3 class="dlt">{gt}</h3>' if gt else '') + f'<div class="dls">{bb}</div></div>'
        note = f'<p class="note">{it["note"]}</p>' if it["note"] else ""
        secs += (f'<section class="item" id="{it["id"]}"><h2>{it["title"]}</h2><p class="lead">{it["lead"]}</p>'
                 f'<div class="shots">{figs}</div><table class="spec">{rows}</table><div class="dlgs">{btns}</div>{note}</section>')
    chk = "".join(f"<li>{c}</li>" for c in CHECKLIST)
    html = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>TechNext Marketing Materials</title>
<meta name="description" content="Print-ready TechNext marketing materials for printing suppliers: stationery, uniform and merch, events and signage, campaign variants and a flyer.">
<link rel="icon" href="img/plane-blue.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap" rel="stylesheet">
<style>{PAGE_CSS}{PAGE_CSS_EXTRA}</style>
</head>
<body>
<header class="top"><div class="wrap">
 <img src="img/logo-h.svg" alt="TechNext" width="188" height="26">
 <span class="sep"></span><b>Marketing Materials</b>
 <nav aria-label="Page"><a href="https://technextsg.github.io/brand-presentations/brand/index.html">Brand book</a><a href="../">Branding kit</a><a href="#checklist">Send to printer</a></nav>
</div></header>
<main class="wrap">
 <section class="hero">
  <h1>TechNext Marketing Materials</h1>
  <p>Print-ready files for suppliers. Every item leads with the brand: the TechNext logo, the brand line and the paper plane, not the current campaign.</p>
  <p class="usewhen"><b>Brand first.</b> Use the brand versions by default (one idea: the paper plane, as a flat folded shape and a dashed flight path): <em>We advise first, then deliver the whole solution.</em> The one campaign item, the BIR CAS roll-up, is a variant to use only while the 5 Days* BIR CAS Set-Up campaign is running.</p>
  <a class="brandlink" href="https://technextsg.github.io/brand-presentations/brand/index.html">Open the TechNext brand book</a>
  <div class="jump" aria-label="Families">{jump}<a href="#checklist">Send to printer</a></div>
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
    """copy to the repo folder and the Drive print folder, md5-verify. Superseded files in Drive go to '00. old' (never deleted)."""
    bad = 0
    copy_verify(OUT / "index.html", HERE / "index.html")
    names = {f.name for f in FILES.iterdir()}
    for f in sorted(FILES.iterdir()):
        bad += not copy_verify(f, HERE / "files" / f.name)
    for f in (HERE / "files").iterdir():
        if f.name not in names:
            f.unlink(); print("removed from repo files/ (superseded):", f.name)
    for f in sorted(IMG.iterdir()):
        bad += not copy_verify(f, HERE / "img" / f.name)
    old = DRIVE_DIR / "00. old"; old.mkdir(parents=True, exist_ok=True)
    def archive(p):
        dst = old / p.name
        i = 1
        while dst.exists():
            dst = old / f"{p.stem} (v{i}){p.suffix}"; i += 1
        shutil.move(str(p), str(dst)); print("-> 00. old:", dst.name)
    for f in sorted(DRIVE_DIR.iterdir()):
        if f.is_file() and f.name not in names:
            archive(f)
    for f in sorted(FILES.iterdir()):
        dst = DRIVE_DIR / f.name
        if dst.exists() and md5(dst) != md5(f):
            archive(dst)
        bad += not copy_verify(f, dst)
    print("publish done, md5 failures:", bad)


# ------------------------------------------------------------------ main
def main(args):
    load_logos(); load_expect()
    todo = args or ["all"]
    if "all" in todo: todo = ["cards", "lanyard", "garments", "banners", "items", "page"]
    for t in todo:
        fn = globals().get(f"cmd_{t}")
        if fn: fn()
        elif t == "cards": build_cards()
        elif t == "lanyard": build_lanyard()
        else: print("unknown", t)

if __name__ == "__main__":
    main(sys.argv[1:])
