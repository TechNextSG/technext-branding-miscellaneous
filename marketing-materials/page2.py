"""Compact index.html + per-item JPG previews + ZIPs. Run: python page2.py"""
import re, json, zipfile, html as H
from pathlib import Path
from PIL import Image
import build as b

OUT, FILES, IMG = b.OUT, b.FILES, b.IMG
BRANDBOOK = "https://technextsg.github.io/brand-presentations/brand/index.html"

GROUPS = [("Stationery", ["business-card", "id-card", "letterhead"]),
          ("Uniform &amp; merch", ["jacket", "tshirt", "lanyard", "stickers"]),
          ("Events &amp; signage", ["rollup", "tarpaulin", "table-top", "booth", "flyer"]),
          ("Campaign", ["campaign"])]
SIZE = {"business-card": "88.9 x 50.8 mm (3.5 x 2 in), 2 sides", "id-card": "CR80 54 x 85.6 mm, 2 sides", "letterhead": "A4 210 x 297 mm",
        "jacket": "Size M flat, logo 90 mm", "tshirt": "Size M flat, logo 100 mm", "lanyard": "20 x 900 mm, 2 colourways", "stickers": "A4 sheet, 15 x 50 mm round",
        "rollup": "80 x 200 cm", "tarpaulin": "6 x 3 ft", "table-top": "A3 landscape", "booth": "3 x 2.4 m, 2 walls", "flyer": "A4 210 x 297 mm", "campaign": "80 x 200 cm"}
TITLE = {"rollup": "Roll-up banner", "tarpaulin": "Tarpaulin", "table-top": "Table-top sign", "booth": "Booth back wall", "campaign": "Roll-up, BIR CAS campaign",
         "letterhead": "Letterhead", "flyer": "Brand flyer", "stickers": "Sticker sheet", "lanyard": "ID lace (lanyard)", "tshirt": "T-shirt", "jacket": "Black jacket"}

def garment_override(its):
    from garments import J, T, JLOGO, TEE_LOGO
    COL = "Brand Blue #3167CA (RGB). Printer: match to a hard proof; we approve the proof before the run."
    for it in its:
        if it["id"] == "jacket":
            h = JLOGO["w"] * b.LOGO_AR
            it["imgs"] = [("jacket-mockup.png", "Black jacket, front and back (back is blank)"), ("jacket-placement.png", "Jacket placement diagram: HPS line, 200 mm drop, 90 mm width, 110 mm from the zip")]
            it["spec"] = [("Logo", f"Horizontal logo, white thread, {JLOGO['w']} mm wide x {h:.1f} mm high, level, left chest, front only."),
                ("Placement", f"Top edge {JLOGO['top']} mm below the shoulder-neck point (HPS), roughly upper chest and well clear of the collar. Centre {JLOGO['cx']} mm from the zip on the wearer's left. Indicative for size M: supplier confirms on the garment."),
                ("Garment (size M flat)", f"Plain black zip jacket: chest {J['chest']} mm, body length {J['length']} mm from HPS, straight stand collar {J['collar']} mm, centre-front zip, set-in sleeves {J['sleeve']} mm, 60 mm rib waistband, {J['cuff_w']} x {J['cuff_h']} mm rib cuffs, two angled welt pockets."),
                ("Back and sleeves", "Blank: no embroidery or print on the back, sleeves, collar or cuffs."),
                ("Artwork", "Solid single colour, no gradients. Thinnest strokes of the light 'Tech' lettering are about 1.3 mm at 90 mm wide."),
                ("Colours", "White thread on black. Embroiderer matches the nearest thread to white."),
                ("Finish", "Embroidery with cutaway backing; stitch file (DST/PES) digitised by the embroiderer from the vector and approved on a sample.")]
            it["note"] = "The PDF is drawn in black so it shows on a white page; the thread colour is white. The SVG is white on transparent. Vector artwork is not a stitch file."
            it["btn"] = [("Logo 90 mm", [("PDF", "04-technext-jacket-logo-90mm-vector.pdf"), ("SVG", "04-technext-jacket-logo-90mm-white-thread.svg")]),
                         ("Placement + mock-up", [("PDF diagram", "04-technext-jacket-placement-diagram.pdf"), ("PNG mock-up", "04-technext-jacket-mockup.png")])]
        if it["id"] == "tshirt":
            h = TEE_LOGO["w"] * b.LOGO_AR
            it["imgs"] = [("tshirt-mockup-white.png", "White T-shirt, blue logo, front and back (back is blank)"), ("tshirt-mockup-black.png", "Black T-shirt, white logo"), ("tshirt-mockup-blue.png", "Blue T-shirt, white logo"),
                          ("tshirt-placement-white.png", "White T-shirt placement: HPS line, 180 mm drop, 100 mm width, 100 mm from centre front"), ("tshirt-placement-black.png", "Black T-shirt placement diagram"), ("tshirt-placement-blue.png", "Blue T-shirt placement diagram")]
            it["spec"] = [("Logo", f"Horizontal logo, {TEE_LOGO['w']} mm wide x {h:.1f} mm high, one flat colour, level, on the wearer's left chest, front only."),
                ("Placement", f"Top edge {TEE_LOGO['top']} mm below the shoulder-neck point (HPS), about 9 cm below the collar seam. Centre {TEE_LOGO['cx']} mm from centre front (halfway to the armhole). Indicative for size M."),
                ("Garment (size M flat)", f"Crew-neck tee: chest {T['chest']} mm, body length {T['length']} mm from HPS, neck width {T['neck_w']} mm, front neck drop {T['neck_drop']} mm to the collar seam, shoulder slope {T['slope']} deg, set-in short sleeves {T['sleeve']} mm."),
                ("Back", "Blank: no print on the back, sleeves or collar."),
                ("Colourways", "White shirt: blue logo #3167CA. Black shirt: white logo. Blue shirt #3167CA: white logo."),
                ("Colours", COL), ("Method", "Silkscreen or DTF, single flat colour (white underbase for the white logo on the blue shirt)."),
                ("Material", "Cotton or cotton-poly crew-neck T-shirt, adult size run.")]
            it["note"] = "Mock-ups and flats are drawings for approval only. Use the white logo file on black and blue shirts, the blue logo file on the white shirt."
            it["btn"] = [("Blue logo (white shirt)", [("PDF", "05-technext-tshirt-chest-logo-100mm-blue-print.pdf"), ("SVG", "05-technext-tshirt-chest-logo-100mm-blue-print.svg"), ("PNG", "05-technext-tshirt-chest-logo-100mm-blue-print-300dpi.png")]),
                         ("White logo (black, blue shirt)", [("PDF", "05-technext-tshirt-chest-logo-100mm-white-print.pdf"), ("SVG", "05-technext-tshirt-chest-logo-100mm-white-print.svg"), ("PNG", "05-technext-tshirt-chest-logo-100mm-white-print-300dpi.png")]),
                         ("Placement + mock-ups", [("PDF diagram", "05-technext-tshirt-placement-diagram.pdf"), ("PNG white", "05-technext-tshirt-mockup-white-shirt.png"), ("PNG black", "05-technext-tshirt-mockup-black-shirt.png"), ("PNG blue", "05-technext-tshirt-mockup-blue-shirt.png")])]

def label(fn):
    ext = fn.rsplit(".", 1)[1].upper()
    n = fn.lower()
    if ext == "PDF":
        if "flat-1to1" in n: return "PDF 1:1"
        if "lanyard" in n and "-print" in n: return "PDF print"
        if "placement" in n: return "PDF diagram"
        return "PDF"
    if ext == "PNG":
        if "front" in n: return "PNG front"
        if "back" in n: return "PNG back"
        if "step-and-repeat" in n and "proof" in n: return "PNG proof"
        if "proof-" in n and "300dpi" not in n: return "PNG proof"
        return "PNG"
    return ext

def kbs(p):
    s = Path(p).stat().st_size
    return f"{s/1048576:.1f} MB" if s > 1048576 else f"{max(1, round(s/1024))} KB"

def build_extras(its):
    """JPG preview + ZIP per item"""
    for it in its:
        n = it["n"]; iid = it["id"]
        src = Image.open(IMG / it["imgs"][0][0]).convert("RGB")
        k = min(1, 2000 / max(src.size))
        if k < 1: src = src.resize((round(src.width * k), round(src.height * k)), Image.LANCZOS)
        jp = f"{n}-technext-{iid}-preview.jpg"
        src.save(FILES / jp, quality=88, optimize=True)
        zp = FILES / f"{n}-technext-{iid}-all-files.zip"
        if zp.exists(): zp.unlink()
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for f in sorted(FILES.glob(f"{n}-*")):
                if f.suffix.lower() != ".zip":
                    z.write(f, f.name)
        it["jpg"] = jp; it["zip"] = zp.name

def default_btns(it):
    out = []
    for gt, ds in it["groups"]:
        out.append((gt, [(label(fn), fn) for fn, lb, kind in ds]))
    return out

def card(it, idx0):
    iid = it["id"]
    bl = it.get("btn") or default_btns(it)
    rows = ""
    for gt, bs in bl:
        btns = ""
        for lb, fn in bs:
            assert (FILES / fn).exists(), fn
            btns += f'<a class="b" href="files/{fn}" download title="{H.escape(fn)} ({kbs(FILES / fn)})">{lb}</a>'
        rows += f'<div class="r">{f"<span>{gt}</span>" if gt else ""}{btns}</div>'
    ex = (f'<a class="b" href="files/{it["jpg"]}" download title="Preview JPG ({kbs(FILES / it["jpg"])})">JPG</a><a class="b z" href="files/{it["zip"]}" download title="Every file of this item, ZIP ({kbs(FILES / it["zip"])})">ZIP</a>')
    assert rows.endswith("</div>"); rows = rows[:-6] + ex + "</div>"
    spec = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in it["spec"])
    note = f'<p class="nt">{it["note"]}</p>' if it.get("note") else ""
    im = it["imgs"][0]
    w, h = Image.open(IMG / im[0]).size
    cnt = f'<i class="n">{len(it["imgs"])} views</i>' if len(it["imgs"]) > 1 else ""
    title = TITLE.get(iid, it["title"])
    return (f'<article class="c" id="{iid}"><button class="t" type="button" data-i="{idx0}" aria-label="Open preview: {H.escape(title)}"><img src="img/{im[0]}" alt="{H.escape(im[1])}" width="{w}" height="{h}" loading="lazy" decoding="async">{cnt}</button>'
            f'<div class="m"><h3>{title}</h3><p class="s">{SIZE[iid]}</p>{rows}'
            f'<details><summary>Spec</summary><table>{spec}</table>{note}</details></div></article>')

CSS = """
@font-face{font-family:"Plus Jakarta Sans";src:url(fonts/plus-jakarta-sans-latin.woff2) format("woff2");font-weight:200 800;font-display:swap}
@font-face{font-family:Inter;src:url(fonts/inter-latin.woff2) format("woff2");font-weight:100 900;font-display:swap}
:root{--blue:#3167CA;--deep:#1E4691;--pale:#DDE7F8;--wash:#EAF0FB;--ink:#1F1F3D;--body:#4C4C63;--line:#E3E7F0;--pj:"Plus Jakarta Sans",Inter,system-ui,sans-serif}
*{box-sizing:border-box}html,body{margin:0}
body{background:#fff;color:var(--body);font:14px/1.5 Inter,system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--blue)}
main{max-width:1480px;margin:0 auto;padding:18px 16px 28px}
h1{font:800 20px/1.2 var(--pj);color:var(--ink);margin:0}
.sub{margin:4px 0 0;font-size:13px}
.sub a{font-weight:600}
h2{font:800 11px/1 var(--pj);letter-spacing:.14em;text-transform:uppercase;color:var(--deep);margin:20px 0 8px}
.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:12px;align-items:start}
.c{border:1px solid var(--line);border-radius:10px;overflow:hidden;background:#fff;display:flex;flex-direction:column;min-width:0}
.t{position:relative;display:block;width:100%;height:200px;padding:8px;margin:0;border:0;background:var(--wash);cursor:zoom-in}
.t img{display:block;width:100%;height:100%;object-fit:contain}
.t:focus-visible,.b:focus-visible,summary:focus-visible,.lb button:focus-visible{outline:3px solid var(--blue);outline-offset:-3px}
.n{position:absolute;right:8px;bottom:8px;font:600 11px/1 Inter,sans-serif;font-style:normal;background:#fff;color:var(--deep);border:1px solid var(--line);border-radius:999px;padding:4px 8px}
.m{padding:10px 12px 8px}
h3{font:700 15px/1.25 var(--pj);color:var(--ink);margin:0}
.s{margin:2px 0 6px;font-size:12px;color:#5A5F78}
.r{display:flex;flex-wrap:wrap;align-items:center;gap:4px;margin:0 0 4px}
.r span{flex:0 0 100%;font-size:11px;color:#5A5F78}
.b{display:inline-flex;align-items:center;justify-content:center;min-height:32px;min-width:44px;padding:0 10px;border:1px solid var(--blue);border-radius:6px;font:600 12px/1 Inter,sans-serif;text-decoration:none;color:var(--blue);background:#fff;white-space:nowrap}
.b:hover{background:var(--wash)}
.b.z{background:var(--blue);color:#fff}.b.z:hover{background:var(--deep)}
details{border-top:1px solid var(--line);margin-top:6px}
summary{cursor:pointer;font:600 12px/1 Inter,sans-serif;color:var(--deep);padding:0;min-height:36px;display:flex;align-items:center}
table{border-collapse:collapse;width:100%;font-size:12px;margin:0 0 6px}
th,td{vertical-align:top;text-align:left;padding:4px 0;border-top:1px solid var(--line)}
th{width:34%;padding-right:8px;color:var(--ink);font-weight:600}
.nt{font-size:12px;margin:2px 0 6px}
.chk{margin-top:20px;font-size:13px}
.chk summary{font-size:13px}
.chk ol{margin:4px 0 0;padding-left:20px}.chk li{margin:2px 0}
.lb{position:fixed;inset:0;z-index:50;background:rgba(15,20,40,.94);display:none;flex-direction:column;touch-action:pan-y}
.lb.on{display:flex}
.lb .st{flex:1;min-height:0;display:flex;align-items:center;justify-content:center;padding:8px 56px}
.lb img{max-width:100%;max-height:100%;width:auto;height:auto;object-fit:contain;border-radius:4px;box-shadow:0 8px 40px rgba(0,0,0,.35)}
.lb .cp{color:#fff;text-align:center;padding:8px 56px 14px;font-size:13px;min-height:44px}
.lb button{position:absolute;width:44px;height:44px;border:0;border-radius:50%;background:rgba(255,255,255,.16);color:#fff;font:600 22px/1 Inter,sans-serif;cursor:pointer}
.lb button:hover{background:rgba(255,255,255,.3)}
.lb .x{top:8px;right:8px}.lb .p{left:6px;top:50%;margin-top:-22px}.lb .nx{right:6px;top:50%;margin-top:-22px}
@media (max-width:700px){.b{min-height:44px}summary{min-height:44px}.t{height:190px}.lb .st{padding:56px 6px 4px}.lb .cp{padding:8px 12px 14px}.lb .p{top:auto;bottom:6px;left:8px;margin:0}.lb .nx{top:auto;bottom:6px;right:8px;margin:0}}
@media (prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}
"""

JS = """
(function(){
var G=JSON.parse(document.getElementById('gal').textContent),lb=document.getElementById('lb'),im=lb.querySelector('img'),cp=lb.querySelector('.cp'),i=0,last=null,x0=null;
function show(k){i=(k+G.length)%G.length;var g=G[i];im.src=g[0];im.width=g[1];im.height=g[2];im.alt=g[3];cp.textContent=g[3]+'  ('+(i+1)+' / '+G.length+')'}
function open(k,el){last=el;show(k);lb.classList.add('on');document.body.style.overflow='hidden';lb.querySelector('.x').focus()}
function close(){lb.classList.remove('on');document.body.style.overflow='';im.removeAttribute('src');if(last)last.focus()}
document.querySelectorAll('.t').forEach(function(b){b.addEventListener('click',function(){open(+b.dataset.i,b)})});
lb.querySelector('.x').onclick=close;lb.querySelector('.p').onclick=function(){show(i-1)};lb.querySelector('.nx').onclick=function(){show(i+1)};
lb.addEventListener('click',function(e){if(e.target===lb||e.target.classList.contains('st'))close()});
document.addEventListener('keydown',function(e){if(!lb.classList.contains('on'))return;if(e.key==='Escape')close();else if(e.key==='ArrowLeft')show(i-1);else if(e.key==='ArrowRight')show(i+1)});
lb.addEventListener('touchstart',function(e){x0=e.touches[0].clientX},{passive:true});
lb.addEventListener('touchend',function(e){if(x0===null)return;var d=e.changedTouches[0].clientX-x0;x0=null;if(Math.abs(d)>50)show(d<0?i+1:i-1)},{passive:true});
})();
"""

def main():
    b.load_logos()
    its = {it["id"]: it for it in b.items()}
    lst = list(its.values())
    garment_override(lst)
    build_extras(lst)
    gal = []; secs = ""
    for gname, ids in GROUPS:
        cards = ""
        for iid in ids:
            it = its[iid]
            idx0 = len(gal)
            for f, alt in [(x[0], x[1]) for x in it["imgs"]]:
                w, h = Image.open(IMG / f).size
                gal.append([f"img/{f}", w, h, f"{TITLE.get(iid, it['title'])}: {alt}"])
            cards += card(it, idx0)
        secs += f'<h2>{gname}</h2><div class="g">{cards}</div>'
    chk = "".join(f"<li>{c}</li>" for c in b.CHECKLIST)
    chk = chk.replace("T-shirts and the jacket: the logo goes on the front left chest only. The back stays blank: no print, no large plane or URL lockup.",
                      "T-shirts and the jacket: the logo goes on the front left chest only, at the sizes and distances in the placement diagram. The back stays blank.")
    page = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>TechNext print materials</title>
<meta name="description" content="Print-ready TechNext materials for suppliers: PDF, PNG, SVG, JPG and ZIP per item.">
<link rel="icon" href="img/plane-blue.png">
<style>{CSS}</style>
</head>
<body>
<main>
<h1>TechNext print materials</h1>
<p class="sub">Click a preview to enlarge. Send suppliers the PDF, or the ZIP with every file. Brand first; BIR CAS only on the campaign item. <a href="{BRANDBOOK}">Brand book</a></p>
{secs}
<details class="chk"><summary>Send to printer: checklist</summary><ol>{chk}</ol></details>
</main>
<div class="lb" id="lb" role="dialog" aria-modal="true" aria-label="Preview"><button class="x" type="button" aria-label="Close">&times;</button><button class="p" type="button" aria-label="Previous">&lsaquo;</button><button class="nx" type="button" aria-label="Next">&rsaquo;</button><div class="st"><img alt="" width="1" height="1"></div><div class="cp" aria-live="polite"></div></div>
<script type="application/json" id="gal">{json.dumps(gal)}</script>
<script>{JS}</script>
</body>
</html>
'''
    page.encode("ascii")
    (OUT / "index.html").write_text(page, encoding="ascii")
    print("page", len(page), "gallery", len(gal))

if __name__ == "__main__":
    main()
