"""Apparel tech flats at real scale (1 unit = 1 mm, size M). Origin: x=0 centre front, y=0 shoulder-neck point (HPS)."""
import math
BLUE, DEEP = "#3167CA", "#1E4691"
LOGO_AR = 176 / 1275
PINK = "#E0457B"

def f(p): return f"{p[0]:.1f},{p[1]:.1f}"
def mx(p): return (-p[0], p[1])

def poly_sym(pts_left_seq):
    """pts_left_seq: list of segments ('L',pt)|('C',c1,c2,p) for the LEFT half walked top->bottom; returns closed path
    going down the left side, across (caller adds), and back up the mirrored right side."""
    raise NotImplementedError

def left_to_path(start, segs):
    d = "M" + f(start); cur = start; starts = []
    for s in segs:
        starts.append(cur)
        if s[0] == "L": d += " L" + f(s[1]); cur = s[1]
        else: d += f" C{f(s[1])} {f(s[2])} {f(s[3])}"; cur = s[3]
    return d, cur, starts

def mirror_back(segs, starts):
    d = ""
    for s, st in zip(reversed(segs), reversed(starts)):
        m = mx(st)
        if s[0] == "L": d += " L" + f(m)
        else: d += f" C{f(mx(s[2]))} {f(mx(s[1]))} {f(m)}"
    return d

def sym(det):
    return f'<g>{det}</g><g transform="scale(-1,1)">{det}</g>'

# ------------------------------------------------------------------ T-shirt, size M
TEE = {
 "white": dict(fill="#F8F9FC", line="#9AA4BA", seam="#B4BDCF", band="#E6EBF4", inside="#CFD6E4", ink=BLUE, edge="#0A1230", eo=.10),
 "black": dict(fill="#23232B", line="#050507", seam="#4A4A58", band="#18181E", inside="#0C0C10", ink="#FFFFFF", edge="#000000", eo=.38),
 "blue": dict(fill=BLUE, line=DEEP, seam="#6A97E6", band="#2B5DB8", inside="#1B418A", ink="#FFFFFF", edge="#0A1E4A", eo=.22),
}
T = dict(chest=520, length=720, neck_w=180, neck_drop=90, rib=20, slope=20, sleeve=200)

def tee_geom():
    sp_x = 235
    SP = (sp_x, (sp_x - T["neck_w"] / 2) * math.tan(math.radians(T["slope"])))      # shoulder point
    U = (T["chest"] / 2, 245)                                                       # underarm
    a1, a2 = math.radians(30), math.radians(32)
    O = (SP[0] + T["sleeve"] * math.cos(a1), SP[1] + T["sleeve"] * math.sin(a1))   # sleeve hem, outer
    I = (U[0] + 135 * math.cos(a2), U[1] + 135 * math.sin(a2))                      # sleeve hem, inner
    return SP, U, O, I

def tee_g(colour, view, logo=True, logo_fn=None):
    c = TEE[colour]; g = f"t{colour}{view}"
    SP, U, O, I = tee_geom()
    hw = T["neck_w"] / 2; nd = T["neck_drop"]; rb = T["rib"]
    slope = math.tan(math.radians(T["slope"]))
    L = lambda p: (-p[0], p[1])
    hps = (-hw, 0)
    # left half of silhouette, walked from HPS: shoulder -> sleeve -> hem -> underarm -> side -> hem
    segs = [("L", L(SP)), ("L", L(O)), ("L", L(I)), ("L", L(U)),
            ("C", (-258, 330), (-249, 410), (-250, 490)), ("C", (-250, 580), (-254, 650), (-256, 712)),
            ("C", (-256, 718), (-252, 720), (-246, 720)), ("L", (0, 720))]
    d, cur, starts = left_to_path(hps, segs)
    d += mirror_back(segs, starts)
    ns = nd if view == "front" else 22        # neck seam drop
    k = 0.5523
    seam = f" C{f((hw, ns * k))} {f((hw * k, ns))} {f((0, ns))} C{f((-hw * k, ns))} {f((-hw, ns * k))} {f((-hw, 0))}"
    sil = d + seam + " Z"
    sil_cl = sil
    # armhole seam (sleeve cap) left
    arm = f"M{f(L(SP))} C{f((-221, 112))} {f((-221, 188))} {f(L(U))}"
    ang = math.radians(30)
    dvec = (math.cos(ang), math.sin(ang))
    # hem stitch on sleeve: parallel to hem, 18 mm in (towards the shoulder)
    ox, oy = O; ix, iy = I
    ho = (ox - 18 * math.cos(math.radians(31)), oy - 18 * math.sin(math.radians(31)))
    hi = (ix - 18 * math.cos(math.radians(32)), iy - 18 * math.sin(math.radians(32)))
    det = (f'<path d="{arm}" fill="none" stroke="{c["edge"]}" stroke-opacity=".08" stroke-width="9" stroke-linecap="round"/>'
           f'<path d="{arm}" fill="none" stroke="{c["seam"]}" stroke-width="2"/>'
           f'<path d="M{f(L(ho))} L{f(L(hi))}" fill="none" stroke="{c["seam"]}" stroke-width="1.6" stroke-dasharray="7 5"/>')
    hem = f'<path d="M-246,700 L246,700" fill="none" stroke="{c["seam"]}" stroke-width="1.6" stroke-dasharray="7 5"/>'
    # shading
    shade = (f'<linearGradient id="{g}h" gradientUnits="userSpaceOnUse" x1="-408" y1="0" x2="408" y2="0">'
             f'<stop offset="0" stop-color="{c["edge"]}" stop-opacity="{c["eo"]*.55:.3f}"/><stop offset=".2" stop-color="{c["edge"]}" stop-opacity="{c["eo"]*.15:.3f}"/>'
             f'<stop offset=".34" stop-color="{c["edge"]}" stop-opacity="0"/><stop offset=".66" stop-color="{c["edge"]}" stop-opacity="0"/>'
             f'<stop offset=".8" stop-color="{c["edge"]}" stop-opacity="{c["eo"]*.15:.3f}"/><stop offset="1" stop-color="{c["edge"]}" stop-opacity="{c["eo"]*.55:.3f}"/></linearGradient>')
    # rib collar
    iw = hw - rb * 0.9
    if view == "front":
        outer = f"M{f((-hw,0))} C{f((-hw, nd*k))} {f((-hw*k, nd))} {f((0, nd))} C{f((hw*k, nd))} {f((hw, nd*k))} {f((hw, 0))}"
        idp = nd - rb
        top_y = -iw * slope * 0 - (hw - iw) * slope
        inner = f"{f((iw, top_y))} C{f((iw, idp*k + top_y*0))} {f((iw*k, idp))} {f((0, idp))} C{f((-iw*k, idp))} {f((-iw, idp*k))} {f((-iw, top_y))}"
        rib = outer + f" L{inner} Z"
        # back panel interior seen through the opening
        t_ = f"M{f((-iw, top_y))} C{f((-iw, top_y+4))} {f((-40, 3))} {f((0, 3))} C{f((40, 3))} {f((iw, top_y+4))} {f((iw, top_y))}"
        back_s = f"C{f((iw, 6))} {f((40, 24))} {f((0, 24))} C{f((-40, 24))} {f((-iw, 6))} {f((-iw, top_y))} Z"
        inside = (f'<path d="{t_} L{f((iw, idp*0+top_y))} C{f((iw, idp*k))} {f((iw*k, idp))} {f((0, idp))} C{f((-iw*k, idp))} {f((-iw, idp*k))} {f((-iw, top_y))} Z" fill="{c["inside"]}"/>'
                  f'<path d="{t_} L{f((iw, 6))} C{f((iw, 6))} {f((40, 24))} {f((0, 24))} C{f((-40, 24))} {f((-iw, 6))} {f((-iw, 6))} Z" fill="{c["band"]}" stroke="{c["seam"]}" stroke-width="1.4" stroke-linejoin="round"/>')
        collar = (f'{inside}<path d="{rib}" fill="{c["band"]}" stroke="{c["line"]}" stroke-width="2.4" stroke-linejoin="round"/>'
                  f'<path d="M{f((-(hw-rb*.45), 0))} C{f((-(hw-rb*.45), (nd-rb*.45)*k))} {f((-(hw-rb*.45)*k, nd-rb*.45))} {f((0, nd-rb*.45))} C{f(((hw-rb*.45)*k, nd-rb*.45))} {f(((hw-rb*.45), (nd-rb*.45)*k))} {f(((hw-rb*.45), 0))}" fill="none" stroke="{c["seam"]}" stroke-width="1.4" stroke-dasharray="6 4"/>')
    else:
        outer = f"M{f((-hw,0))} C{f((-hw, 12))} {f((-50, 22))} {f((0, 22))} C{f((50, 22))} {f((hw, 12))} {f((hw, 0))}"
        top_y = -(hw - iw) * slope
        inner = f"{f((iw, top_y))} C{f((iw, top_y+4))} {f((40, 3))} {f((0, 3))} C{f((-40, 3))} {f((-iw, top_y+4))} {f((-iw, top_y))}"
        rib = outer + f" L{inner} Z"
        collar = (f'<path d="{rib}" fill="{c["band"]}" stroke="{c["line"]}" stroke-width="2.4" stroke-linejoin="round"/>'
                  f'<path d="M{f((-(hw-rb*.3), 4))} C{f((-50, 18))} {f((50, 18))} {f(((hw-rb*.3), 4))}" fill="none" stroke="{c["seam"]}" stroke-width="1.4" stroke-dasharray="6 4"/>')
    body = (f'<defs>{shade}</defs><path d="{sil}" fill="{c["fill"]}" stroke="{c["line"]}" stroke-width="2.6" stroke-linejoin="round"/>'
            f'<path d="{sil}" fill="url(#{g}h)"/>{sym(det)}{hem}{collar}')
    if view == "front" and logo:
        body += (logo_fn or tee_logo)(c["ink"])
    return body

TEE_LOGO = dict(w=100, top=180, cx=100)
def logo_g(x, y, w, fill):
    import build as b
    return f'<g transform="translate({x},{y}) scale({w/1275:.6f})">{b.svg_inner("logo-h-white.svg", fill)}</g>'

def tee_logo(ink):
    L = TEE_LOGO
    return logo_g(L["cx"] - L["w"] / 2, L["top"], L["w"], ink)

def tee_svg(colour, view, w="100%", extra="", logo=True, vb="-430 -30 860 780"):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" style="width:{w};display:block">{tee_g(colour, view, logo)}{extra}</svg>'

def tee_pair_svg(colour, w="100%"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -30 1760 780" style="width:{w};display:block">'
            f'<g transform="translate(440,0)">{tee_g(colour, "front")}</g><g transform="translate(1320,0)">{tee_g(colour, "back")}</g></svg>')

# ------------------------------------------------------------------ Black zip jacket, size M
JK = dict(fill="#1B1B22", line="#040406", seam="#454553", rib="#14141A", inside="#0B0B0F", hl="#23232B", zip="#8C8C9A")
J = dict(chest=560, length=680, collar=50, sleeve=640, cuff_w=100, cuff_h=60, band=60)
JLOGO = dict(w=90, top=200, cx=110)

def jk_geom():
    SP = (255, (255 - 98) * math.tan(math.radians(18)))
    U = (280, 262)
    ang = math.radians(12)
    d1 = (math.sin(ang), math.cos(ang))
    O = (SP[0] + J["sleeve"] * d1[0], SP[1] + J["sleeve"] * d1[1])
    n = (-math.cos(ang), math.sin(ang))
    I = (O[0] + J["cuff_w"] * n[0], O[1] + J["cuff_w"] * n[1])
    return SP, U, O, I, d1

def jacket_g(view="front", logo=True):
    c = JK
    SP, U, O, I, d1 = jk_geom()
    L = lambda p: (-p[0], p[1])
    hw = 98
    segs = [("L", L(SP)), ("L", L(O)), ("L", L(I)), ("L", L(U)), ("L", (-272, 680)), ("L", (0, 680))]
    d, cur, starts = left_to_path((-hw, 0), segs)
    d += mirror_back(segs, starts)
    nd = 30 if view == "front" else 8
    d += f" C{f((hw, nd*.55))} {f((hw*.55, nd))} {f((0, nd))} C{f((-hw*.55, nd))} {f((-hw, nd*.55))} {f((-hw, 0))} Z"
    # cuff
    def along(p, q, dist):
        dx, dy = q[0] - p[0], q[1] - p[1]; ln = (dx * dx + dy * dy) ** .5
        return (p[0] + dx / ln * dist, p[1] + dy / ln * dist)
    cu = along(O, SP, J["cuff_h"]); ci = along(I, U, J["cuff_h"])     # cuff edges are the sleeve edges
    cuff = f'<path d="M{f(L(O))} L{f(L(I))} L{f(L(ci))} L{f(L(cu))} Z" fill="{c["rib"]}" stroke="{c["seam"]}" stroke-width="2" stroke-linejoin="round"/>'
    for i in range(1, 12):
        t = i / 12
        a_ = (O[0] + (I[0] - O[0]) * t, O[1] + (I[1] - O[1]) * t)
        b2 = (cu[0] + (ci[0] - cu[0]) * t, cu[1] + (ci[1] - cu[1]) * t)
        cuff += f'<path d="M{f(L(a_))} L{f(L(b2))}" stroke="{c["seam"]}" stroke-width="1.2" opacity=".55"/>'
    arm = f"M{f(L(SP))} C{f((-236, 120))} {f((-236, 205))} {f(L(U))}"
    band = f'<path d="M-272,620 L272,620 L272,680 L-272,680 Z" fill="{c["rib"]}" stroke="{c["seam"]}" stroke-width="2" stroke-linejoin="round"/>'
    for x in range(-264, 268, 8):
        band += f'<path d="M{x},622 L{x},678" stroke="{c["seam"]}" stroke-width="1.2" opacity=".5"/>'
    det = (f'<path d="{arm}" fill="none" stroke="#000" stroke-opacity=".25" stroke-width="9" stroke-linecap="round"/>'
           f'<path d="{arm}" fill="none" stroke="{c["seam"]}" stroke-width="2"/>{cuff}')
    shade = ('<linearGradient id="jh" gradientUnits="userSpaceOnUse" x1="-390" y1="0" x2="390" y2="0"><stop offset="0" stop-color="#000" stop-opacity=".3"/><stop offset=".12" stop-color="#000" stop-opacity=".06"/><stop offset=".3" stop-color="#fff" stop-opacity=".02"/>'
             '<stop offset=".5" stop-color="#fff" stop-opacity=".04"/><stop offset=".7" stop-color="#fff" stop-opacity=".02"/><stop offset=".88" stop-color="#000" stop-opacity=".06"/><stop offset="1" stop-color="#000" stop-opacity=".3"/></linearGradient>')
    ct = -J["collar"]
    if view == "front":
        # collar: two halves following the neckline, straight 50 mm stand; interior of back collar visible above
        dip = nd + ct          # top edge at centre front
        top = f"M{f((-hw+4, ct))} C{f((-60, ct+6))} {f((-24, dip-6))} {f((0, dip))} C{f((24, dip-6))} {f((60, ct+6))} {f((hw-4, ct))}"
        inside = f'<path d="M{f((-hw+4, ct))} L{f((-hw+8, ct-12))} Q{f((0, ct-20))} {f((hw-8, ct-12))} L{f((hw-4, ct))} C{f((60, ct+6))} {f((24, dip-6))} {f((0, dip))} C{f((-24, dip-6))} {f((-60, ct+6))} {f((-hw+4, ct))} Z" fill="{c["inside"]}" stroke="{c["line"]}" stroke-width="2" stroke-linejoin="round"/>'
        collar = (f'{inside}<path d="{top} L{f((hw,0))} C{f((hw, nd*.55))} {f((hw*.55, nd))} {f((0, nd))} C{f((-hw*.55, nd))} {f((-hw, nd*.55))} {f((-hw, 0))} Z" fill="{c["hl"]}" stroke="{c["line"]}" stroke-width="2.4" stroke-linejoin="round"/>'
                  f'<path d="M{f((-hw+8, ct+10))} C{f((-60, ct+16))} {f((-26, dip+4))} {f((-6, dip+8))} M{f((hw-8, ct+10))} C{f((60, ct+16))} {f((26, dip+4))} {f((6, dip+8))}" fill="none" stroke="{c["seam"]}" stroke-width="1.5" stroke-dasharray="6 4"/>')
        zip_ = (f'<path d="M0,{dip} L0,680" stroke="#000" stroke-width="12"/><path d="M-5.5,{dip} L-5.5,680 M5.5,{dip} L5.5,680" stroke="{c["seam"]}" stroke-width="1.6" fill="none"/>'
                f'<path d="M0,{dip} L0,680" stroke="{c["zip"]}" stroke-width="2.2" stroke-dasharray="2.2 2.8" fill="none"/>'
                f'<rect x="-8" y="{dip-6}" width="16" height="15" rx="4" fill="#5A5A68" stroke="#000" stroke-width="1.4"/>'
                f'<path d="M-4.5,{dip+8} L-4.5,{dip+34} Q-4.5,{dip+39} 0,{dip+39} Q4.5,{dip+39} 4.5,{dip+34} L4.5,{dip+8} Z" fill="#6A6A78" stroke="#000" stroke-width="1.4"/><ellipse cx="0" cy="{dip+22}" rx="2" ry="5" fill="#0B0B0F"/>')
        pk = ""
        for sgn in (-1, 1):
            a = (sgn * 208, 425); b_ = (sgn * 176, 548)
            pk += (f'<path d="M{f(a)} L{f(b_)}" stroke="#000" stroke-width="9" stroke-linecap="round"/><path d="M{f(a)} L{f(b_)}" stroke="{c["seam"]}" stroke-width="1.6" fill="none"/>'
                   f'<path d="M{f((a[0]+sgn*6, a[1]-2))} L{f((b_[0]+sgn*6, b_[1]-2))}" stroke="{c["seam"]}" stroke-width="1.3" stroke-dasharray="5 4" fill="none" opacity=".8"/>')
        lg = ""
        if logo:
            lg = logo_g(JLOGO["cx"] - JLOGO["w"] / 2, JLOGO["top"], JLOGO["w"], "#FFFFFF")
        body = f'{sym(det)}{band}{pk}{collar}{zip_}{lg}'
    else:
        dip = ct
        collar = (f'<path d="M{f((-hw,0))} C{f((-hw, 5))} {f((-50, nd))} {f((0, nd))} C{f((50, nd))} {f((hw, 5))} {f((hw,0))} L{f((hw-3, ct))} Q{f((0, ct-6))} {f((-hw+3, ct))} Z" fill="{c["hl"]}" stroke="{c["line"]}" stroke-width="2.4" stroke-linejoin="round"/>'
                  f'<path d="M{f((-hw+8, ct+10))} Q{f((0, ct+6))} {f((hw-8, ct+10))}" fill="none" stroke="{c["seam"]}" stroke-width="1.5" stroke-dasharray="6 4"/>')
        yoke = f'<path d="M-254,128 C-120,150 120,150 254,128" fill="none" stroke="{c["seam"]}" stroke-width="1.8"/><path d="M0,{nd} L0,620" stroke="{c["seam"]}" stroke-width="1.4" fill="none" opacity=".8"/>'
        body = f'{sym(det)}{band}{yoke}{collar}'
    return (f'<defs>{shade}</defs><path d="{d}" fill="{c["fill"]}" stroke="{c["line"]}" stroke-width="2.6" stroke-linejoin="round"/><path d="{d}" fill="url(#jh)"/>{body}')

def jacket_svg(view="front", w="100%", extra="", logo=True, vb="-410 -80 820 790"):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" style="width:{w};display:block">{jacket_g(view, logo)}{extra}</svg>'

def jacket_pair_svg(w="100%"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -80 1640 790" style="width:{w};display:block">'
            f'<g transform="translate(410,0)">{jacket_g("front")}</g><g transform="translate(1230,0)">{jacket_g("back")}</g></svg>')

# ------------------------------------------------------------------ dimension drawing helpers (units = mm of the flat)
def dim_h(x1, x2, y, label, fs=20, above=True, col=PINK):
    ty = y - 11 if above else y + fs + 9
    return (f'<g stroke="{col}" stroke-width="1.8" fill="none"><path d="M{x1},{y} L{x2},{y}"/><path d="M{x1},{y-8} v16 M{x2},{y-8} v16"/></g>'
            f'<text x="{(x1+x2)/2}" y="{ty}" text-anchor="middle" font-family="Inter" font-weight="600" font-size="{fs}" fill="{col}" style="paint-order:stroke;stroke:#fff;stroke-width:3.5px;stroke-linejoin:round">{label}</text>')

def dim_v(x, y1, y2, label, fs=20, left=True, col=PINK):
    tx = x - 12 if left else x + 12
    anc = "end" if left else "start"
    return (f'<g stroke="{col}" stroke-width="1.8" fill="none"><path d="M{x},{y1} L{x},{y2}"/><path d="M{x-8},{y1} h16 M{x-8},{y2} h16"/></g>'
            f'<text x="{tx}" y="{(y1+y2)/2+fs/3}" text-anchor="{anc}" font-family="Inter" font-weight="600" font-size="{fs}" fill="{col}" style="paint-order:stroke;stroke:#fff;stroke-width:3.5px;stroke-linejoin:round">{label}</text>')

def tee_dims(colour="white"):
    Lg = TEE_LOGO; lh = Lg["w"] * LOGO_AR
    lx0 = Lg["cx"] - Lg["w"] / 2; lx1 = Lg["cx"] + Lg["w"] / 2
    hw = T["neck_w"] / 2
    return (f'<path d="M-455,0 L455,0" stroke="{PINK}" stroke-width="1.8" stroke-dasharray="3 5"/>'
            f'<text x="-450" y="-8" font-family="Inter" font-weight="600" font-size="18" fill="{PINK}">HPS line (shoulder-neck point, y = 0)</text>'
            f'<path d="M0,-12 L0,730" stroke="#8A93AB" stroke-width="1.5" stroke-dasharray="9 6"/>'
            + dim_h(-hw, hw, -18, f"neck width {T['neck_w']}", fs=17, above=True)
            + dim_v(-150, 0, T["neck_drop"], "collar seam 90", fs=17)
            + dim_v(450, 0, Lg["top"], f"{Lg['top']} mm", left=False)
            + f'<path d="M{lx1},{Lg["top"]} L450,{Lg["top"]}" stroke="{PINK}" stroke-width="1.2" stroke-dasharray="3 4"/>'
            + f'<rect x="{lx0}" y="{Lg["top"]}" width="{Lg["w"]}" height="{lh:.2f}" fill="none" stroke="{PINK}" stroke-width="1.2" stroke-dasharray="4 3"/>'
            + dim_h(lx0, lx1, Lg["top"] + lh + 26, f"{Lg['w']} mm", above=False)
            + dim_h(0, Lg["cx"], Lg["top"] + lh + 78, f"{Lg['cx']} mm to logo centre", above=False)
            + f'<path d="M{Lg["cx"]},{Lg["top"]-10} L{Lg["cx"]},{Lg["top"]+lh+80}" stroke="{PINK}" stroke-width="1" stroke-dasharray="2 4"/>'
            + dim_h(-260, 260, 400, f"chest {T['chest']}", above=True)
            + dim_v(-455, 0, T["length"], f"{T['length']} mm", left=True))

def jacket_dims():
    Lg = JLOGO; lh = Lg["w"] * LOGO_AR
    lx0 = Lg["cx"] - Lg["w"] / 2; lx1 = Lg["cx"] + Lg["w"] / 2
    return (f'<path d="M-455,0 L455,0" stroke="{PINK}" stroke-width="1.8" stroke-dasharray="3 5"/>'
            f'<text x="-450" y="-8" font-family="Inter" font-weight="600" font-size="18" fill="{PINK}">HPS line (shoulder-neck point, y = 0)</text>'
            f'<path d="M0,-70 L0,700" stroke="#8A93AB" stroke-width="1.5" stroke-dasharray="9 6" opacity=".0"/>'
            + dim_v(450, 0, Lg["top"], f"{Lg['top']} mm", left=False)
            + f'<path d="M{lx1},{Lg["top"]} L450,{Lg["top"]}" stroke="{PINK}" stroke-width="1.2" stroke-dasharray="3 4"/>'
            + f'<rect x="{lx0}" y="{Lg["top"]}" width="{Lg["w"]}" height="{lh:.2f}" fill="none" stroke="{PINK}" stroke-width="1.2" stroke-dasharray="4 3"/>'
            + dim_h(lx0, lx1, Lg["top"] + lh + 26, f"{Lg['w']} mm", above=False)
            + dim_h(0, Lg["cx"], Lg["top"] + lh + 78, f"{Lg['cx']} mm from zip to logo centre", above=False, fs=18)
            + f'<path d="M{Lg["cx"]},{Lg["top"]-10} L{Lg["cx"]},{Lg["top"]+lh+80}" stroke="{PINK}" stroke-width="1" stroke-dasharray="2 4"/>'
            + dim_h(-280, 280, 420, f"chest {J['chest']}", above=True)
            + dim_v(-455, 0, J["length"], f"{J['length']} mm", left=True))
