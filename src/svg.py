"""Inline SVG: icon sprite, GSR hex mark, freighter illustration, sky scenes."""
import math
import random

HEX_PATHS = ('<path d="M0 -50 L-43.3 -25 L-43.3 25 L-22.3 37.1 L20 12.7 L20 -5.77 L-28.3 22.1 L-33.3 19.23 L-33.3 -19.23 L10 -44.2 Z"/>'
             '<path d="M0 50 L43.3 25 L43.3 -25 L22.3 -37.1 L-20 -12.7 L-20 5.77 L28.3 -22.1 L33.3 -19.23 L33.3 19.23 L-10 44.2 Z"/>')


def hex_mark(fill="#a80a0d", w=28, h=29, cls=""):
    c = f' class="{cls}"' if cls else ""
    return (f'<svg{c} viewBox="-50 -52 100 104" width="{w}" height="{h}" fill="{fill}" aria-hidden="true" focusable="false">'
            f'{HEX_PATHS}</svg>')


ICONS = {
    "plane": '<path d="M21 12c0-.9-.8-1.5-1.7-1.5H15L10.5 3H8.6l2.3 7.5H6.4L4.6 8H3l1 4-1 4h1.6l1.8-2.5h4.5L8.6 21h1.9l4.5-7.5h4.3c.9 0 1.7-.6 1.7-1.5z"/>',
    "brief": '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5.5A2.5 2.5 0 0 1 10.5 3h3A2.5 2.5 0 0 1 16 5.5V7"/><path d="M3 13h18"/><path d="M10.5 13v2h3v-2"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-7 8-7s8 3 8 7"/>',
    "box": '<path d="M21 8 12 3 3 8v8l9 5 9-5z"/><path d="M3 8l9 5 9-5"/><path d="M12 13v8"/><path d="M7.5 5.5l9 5"/>',
    "whs": '<path d="M3 21V9l9-5 9 5v12"/><path d="M7 21v-8h10v8"/><path d="M7 17h10"/>',
    "tg": '<path d="M21 4 3 11.4l6.4 2.3L19 7.5l-7.7 8.1.2 4.4 3-3.2 4.6 3.4z"/>',
    "phone": '<path d="M5 4h3.5l2 5-2.4 1.6a11 11 0 0 0 5.3 5.3L15 13.5l5 2V19a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"/>',
    "pin": '<path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7.5l9 6 9-6"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "bat": '<rect x="2.5" y="8" width="16" height="8" rx="2"/><path d="M21.5 11v2"/><path d="M4 4l16 16"/>',
    "mag": '<path d="M5 3h4v8.5a3 3 0 0 0 6 0V3h4v8.5a7 7 0 0 1-14 0z"/><path d="M5 7h4M15 7h4"/>',
    "drop": '<path d="M12 3s6 6.4 6 10.8a6 6 0 0 1-12 0C6 9.4 12 3 12 3z"/>',
    "pill": '<path d="M10.3 3.7a4.8 4.8 0 0 1 6.8 6.8l-6.6 6.6a4.8 4.8 0 0 1-6.8-6.8z"/><path d="M7 10.5l6.5 6.5"/>',
    "fire": '<path d="M12 3c.8 2.9 5 4.9 5 10a5 5 0 0 1-10 0c0-2.4 1.3-4 2.4-5 .3 1.5 1 2.5 2 3 .5-3-1-5.4.6-8z"/>',
    "gem": '<path d="M6.5 4h11L21 9l-9 11L3 9z"/><path d="M3 9h18"/><path d="M9.5 4 12 9l2.5-5"/><path d="M12 20 9 9m3 11 3-11"/>',
    "drone": '<circle cx="6" cy="6" r="2.6"/><circle cx="18" cy="6" r="2.6"/><circle cx="6" cy="18" r="2.6"/><circle cx="18" cy="18" r="2.6"/><rect x="9.3" y="9.3" width="5.4" height="5.4" rx="1.4"/><path d="M8 8l1.5 1.5M16 8l-1.5 1.5M8 16l1.5-1.5M16 16l-1.5-1.5"/>',
    "ban": '<circle cx="12" cy="12" r="9"/><path d="M5.7 5.7l12.6 12.6"/>',
    "leaf": '<path d="M5 19C5 11 11 5 20 5c0 9-6 15-14 15"/><path d="M5 19l8-8"/>',
    "cam": '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7l1.5-3h5L16 7"/><circle cx="12" cy="13.5" r="3.5"/>',
    "scale": '<path d="M5 20h14l-2.2-11H7.2z"/><circle cx="12" cy="5.8" r="2.3"/><path d="M12 8.1V9"/>',
    "ruler": '<rect x="2" y="7.5" width="20" height="9" rx="1.6"/><path d="M6 7.5v3.5M10 7.5v4.5M14 7.5v3.5M18 7.5v4.5"/>',
    "shield": '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
    "truck": '<path d="M2.5 6h11.5v10H2.5z"/><path d="M14 9.5h4l3 3V16h-7"/><circle cx="7" cy="17.5" r="2"/><circle cx="17.5" cy="17.5" r="2"/>',
    "doc": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M9 12h6M9 16h6"/>',
    "qr": '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 14h3v3h-3zM18 18h3v3h-3zM14 20.5h2M20.5 14v2"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3c2.5 2.5 3.8 5.5 3.8 9s-1.3 6.5-3.8 9c-2.5-2.5-3.8-5.5-3.8-9S9.5 5.5 12 3z"/>',
    "copy": '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "ig": '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.3" cy="6.7" r=".8"/>',
    "cart": '<path d="M3 4h2l2.4 11h11.2L21 7.5H6"/><circle cx="9" cy="19.5" r="1.5"/><circle cx="17" cy="19.5" r="1.5"/>',
    "bag": '<path d="M5 8h14l-1 13H6z"/><path d="M9 8V6.5a3 3 0 0 1 6 0V8"/>',
    "cal": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "pct": '<path d="M19 5 5 19"/><circle cx="7" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/>',
    "stack": '<path d="M12 3 3 8l9 5 9-5z"/><path d="M3 12.5l9 5 9-5"/><path d="M3 17l9 5 9-5"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    "cash": '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.8"/><path d="M6 9.5v5M18 9.5v5"/>',
    "sw": '<rect x="6" y="6" width="12" height="12" rx="3"/><path d="M9 6V3h6v3M9 18v3h6v-3"/><path d="M4 4l16 16"/>',
    "shirt": '<path d="M8 3 3.5 5.5 5 10l2-.8V21h10V9.2l2 .8 1.5-4.5L16 3c-.6 1.6-2.1 2.6-4 2.6S8.6 4.6 8 3z"/>',
}


def icon(name, cls="ic"):
    return f'<svg class="{cls}" aria-hidden="true" focusable="false"><use href="#i-{name}"/></svg>'


PLANE = '''<symbol id="plane" viewBox="0 0 640 230">
<defs>
<linearGradient id="gFus" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset=".52" stop-color="#f1f1f4"/><stop offset="1" stop-color="#c4c4cb"/></linearGradient>
<linearGradient id="gWing" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ececf0"/><stop offset="1" stop-color="#b4b4bc"/></linearGradient>
<linearGradient id="gEng" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f7f7f9"/><stop offset="1" stop-color="#a2a2aa"/></linearGradient>
<linearGradient id="gFin" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#d41a1e"/><stop offset="1" stop-color="#8f080b"/></linearGradient>
</defs>
<path d="M318 146 380 147c10 0 16 5 16 11s-6 9-16 9l-60-1z" fill="#9c9ca4"/>
<path d="M470 85 548 14c4-4 8-5 14-5h28c6 0 9 4 10 9l12 58z" fill="url(#gFin)"/>
<path d="M552 14h38c4 0 7 2 8 6l-48 0z" fill="#ffffff" opacity=".22"/>
<svg x="549" y="25" width="38" height="40" viewBox="-50 -52 100 104" fill="#ffffff">''' + HEX_PATHS + '''</svg>
<path d="M26 124C27 104 52 88 100 85L500 82C548 81 590 78 624 70L628 79C600 98 548 128 470 142L104 146C60 146 30 139 26 124z" fill="url(#gFus)"/>
<path d="M102 88 500 85" stroke="#ffffff" stroke-width="2.4" stroke-linecap="round"/>
<path d="M62 119 500 113C540 112 576 104 606 91" fill="none" stroke="#c41216" stroke-width="3.2" stroke-linecap="round"/>
<path d="M44 107C50 99 60 95 72 93L75 100 49 109z" fill="#1d1d1f"/>
<path d="M80 92 98 90 99 98 79 100z" fill="#1d1d1f"/>
<rect x="108" y="92" width="12" height="22" rx="3" fill="none" stroke="#b4b4bc" stroke-width="1.6"/>
<rect x="404" y="88" width="64" height="21" rx="3.5" fill="none" stroke="#b4b4bc" stroke-width="1.6"/>
<text x="134" y="108" font-family="Onest,Arial,sans-serif" font-size="17" font-weight="800" letter-spacing="1.2" fill="#1d1d1f">GSR AIR CARGO</text>
<path d="M540 112 606 100 614 105 596 138 582 139z" fill="url(#gWing)"/>
<path d="M236 134 372 137 448 197c1 4-2 6-6 6h-22z" fill="url(#gWing)"/>
<path d="M236 134 420 203" stroke="#ffffff" stroke-width="1.6" opacity=".85"/>
<path d="M252 145 300 146 314 138 262 135z" fill="#d6d6dc"/>
<path d="M214 158c0-10 8-14 22-14l64 2c14 1 22 7 22 17s-8 16-22 17l-64 2c-14 0-22-6-22-16z" fill="url(#gEng)"/>
<path d="M236 148 300 150" stroke="#ffffff" stroke-width="2" stroke-linecap="round" opacity=".9"/>
<path d="M318 154 338 160 318 171z" fill="#8a8a92"/>
<ellipse cx="216" cy="163" rx="6" ry="17" fill="#2a2a2f"/>
<ellipse cx="217.5" cy="163" rx="3.4" ry="12.5" fill="#55555c"/>
</symbol>'''

CLOUD = ('<symbol id="cloud" viewBox="0 0 220 80">'
         '<path class="cl" d="M30 70c-16 0-26-9-26-21 0-11 9-20 21-21 4-14 17-23 32-23 13 0 24 6 30 16 5-3 11-5 17-5 17 0 31 12 33 27 2 0 4-1 6-1 15 0 27 8 27 19 0 6-4 9-11 9z"/>'
         '<path class="cl2" d="M14 62c6 5 12 8 16 8h150c7 0 11-3 11-9-30 6-110 7-177 1z"/>'
         '</symbol>')


def sprite():
    syms = "".join(f'<symbol id="i-{k}" viewBox="0 0 24 24">{v}</symbol>' for k, v in ICONS.items())
    hexs = f'<symbol id="hex" viewBox="-50 -52 100 104">{HEX_PATHS}</symbol>'
    return (f'<svg width="0" height="0" style="position:absolute;overflow:hidden" aria-hidden="true" focusable="false">'
            f'{syms}{hexs}{PLANE}{CLOUD}</svg>')


# ---------- sky scene ----------
def _bez(p, t):
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = p
    a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
    x = a * x0 + b * x1 + c * x2 + d * x3
    y = a * y0 + b * y1 + c * y2 + d * y3
    dx = 3 * (1 - t) ** 2 * (x1 - x0) + 6 * (1 - t) * t * (x2 - x1) + 3 * t ** 2 * (x3 - x2)
    dy = 3 * (1 - t) ** 2 * (y1 - y0) + 6 * (1 - t) * t * (y2 - y1) + 3 * t ** 2 * (y3 - y2)
    return x, y, math.degrees(math.atan2(dy, dx))


def _range(W, H, seed, base, n, hmin, hmax, layer):
    """Row of individual flat-shaded mountains: lit left face, shadow right face, snow caps on the tall ones."""
    rnd = random.Random(seed)
    lit, shd = [], []
    snl, sns = [], []
    span = W * 1.1
    for i in range(n):
        px = -W * .05 + span * (i + rnd.uniform(.15, .85)) / n
        h = rnd.uniform(hmin, hmax)
        w = h * rnd.uniform(1.25, 1.9)
        py = base - h
        # slightly concave faces: shoulder points sit below the straight line
        ls = (px - w * .45, py + h * .56)
        rs = (px + w * .5, py + h * .6)
        ridge = (px + w * .14, H)
        lit.append(f"M{px - w:.1f} {H} L{ls[0]:.1f} {ls[1]:.1f} L{px:.1f} {py:.1f} L{ridge[0]:.1f} {ridge[1]:.1f}Z")
        shd.append(f"M{px:.1f} {py:.1f} L{rs[0]:.1f} {rs[1]:.1f} L{px + w:.1f} {H} L{ridge[0]:.1f} {ridge[1]:.1f}Z")
        if h > hmin + (hmax - hmin) * .45:
            d = h * .24
            xl = px - w * (d / h) * .82
            xr = px + w * (d / h) * .92
            xm = px + w * .14 * (d / h)
            snl.append(f"M{px:.1f} {py:.1f} L{xm:.1f} {py + d * 1.02:.1f} L{px - w * .05 * (d / h):.1f} {py + d * .72:.1f} L{px - w * .3 * (d / h):.1f} {py + d * 1.05:.1f} L{xl:.1f} {py + d * .98:.1f}Z")
            sns.append(f"M{px:.1f} {py:.1f} L{xr:.1f} {py + d:.1f} L{px + w * .55 * (d / h):.1f} {py + d * .78:.1f} L{xm:.1f} {py + d * 1.02:.1f}Z")
    out = (f'<path class="m{layer}l" d="{" ".join(lit)}"/><path class="m{layer}s" d="{" ".join(shd)}"/>')
    if snl:
        out += f'<path class="snl" d="{" ".join(snl)}"/><path class="sns" d="{" ".join(sns)}"/>'
    return out


def sky(variant, L):
    """variant: d (desktop), t (tablet), m (mobile). L: dict with city labels and the distance caption."""
    V = {
        "d": dict(W=1200, H=400, tas=(118, 168), urc=(452, 112), can=(1064, 300), ivu=(1150, 232),
                  ctrl=((980, 70), (480, 30)), t=0.38, pw=470, fs=15, cs=13, showurc=True, showivu=True,
                  km=(1168, 44), clouds=[(200, 56, .8), (640, 250, .6), (300, 300, .46)],
                  mt=((410, 21, 9, 70, 150), (410, 8, 7, 40, 92))),
        "t": dict(W=900, H=360, tas=(80, 150), urc=(332, 100), can=(800, 270), ivu=(862, 210),
                  ctrl=((740, 80), (370, 30)), t=0.40, pw=360, fs=15, cs=12.5, showurc=True, showivu=True,
                  km=(876, 40), clouds=[(140, 50, .62), (470, 236, .48)],
                  mt=((370, 21, 7, 60, 130), (370, 8, 6, 34, 80))),
        "m": dict(W=420, H=300, tas=(34, 120), urc=None, can=(388, 236), ivu=None,
                  ctrl=((360, 60), (170, 20)), t=0.5, pw=226, fs=14, cs=12, showurc=False, showivu=False,
                  km=(404, 30), clouds=[(60, 36, .42), (200, 214, .36)],
                  mt=((310, 21, 5, 46, 96), (310, 8, 4, 26, 58))),
    }[variant]
    W, H = V["W"], V["H"]
    can, tas = V["can"], V["tas"]
    P = (can, V["ctrl"][0], V["ctrl"][1], tas)
    parts = []
    # mountains (far, then near)
    (b1, s1, n1, lo1, hi1), (b2, s2, n2, lo2, hi2) = V["mt"]
    parts.append(_range(W, H, s1, b1, n1, lo1, hi1, 1))
    parts.append(_range(W, H, s2, b2, n2, lo2, hi2, 2))
    for (cx, cy, sc) in V["clouds"]:
        w, h = 220 * sc, 80 * sc
        parts.append(f'<use href="#cloud" x="{cx - w / 2:.0f}" y="{cy - h / 2:.0f}" width="{w:.0f}" height="{h:.0f}"/>')
    # routes
    d = f"M{can[0]} {can[1]} C{P[1][0]} {P[1][1]} {P[2][0]} {P[2][1]} {tas[0]} {tas[1]}"
    if V["showurc"]:
        u = V["urc"]
        parts.append(f'<path class="arc2" d="M{u[0]} {u[1]} Q{(u[0] + tas[0]) / 2:.0f} {min(u[1], tas[1]) - 70:.0f} {tas[0]} {tas[1]}"/>')
    if V["showivu"]:
        iv = V["ivu"]
        parts.append(f'<path class="road" d="M{iv[0]} {iv[1]} Q{(iv[0] + can[0]) / 2 + 30:.0f} {(iv[1] + can[1]) / 2:.0f} {can[0]} {can[1]}"/>')
    parts.append(f'<path class="arc" d="{d}"/>')
    # points
    parts.append(f'<circle class="halo" cx="{tas[0]}" cy="{tas[1]}" r="15"/><circle class="pt r" cx="{tas[0]}" cy="{tas[1]}" r="6.5"/>')
    parts.append(f'<circle class="pt" cx="{can[0]}" cy="{can[1]}" r="6"/>')
    if V["showurc"]:
        u = V["urc"]
        parts.append(f'<circle class="pt" cx="{u[0]}" cy="{u[1]}" r="5"/>')
    if V["showivu"]:
        iv = V["ivu"]
        parts.append(f'<rect class="pt" x="{iv[0] - 6}" y="{iv[1] - 6}" width="12" height="12" rx="2.5"/>')
    # plane
    x, y, ang = _bez(P, V["t"])
    rot = ang + 180
    pw = V["pw"]
    s = pw / 640
    px, py = x - 330 * s, y - 116 * s
    parts.append(f'<g class="bob"><use href="#plane" x="{px:.1f}" y="{py:.1f}" width="{pw}" height="{230 * s:.1f}" transform="rotate({rot:.1f} {x:.1f} {y:.1f})"/></g>')
    # labels
    fs, cs = V["fs"], V["cs"]
    parts.append(f'<text class="lbl lab" x="{tas[0] - 6}" y="{tas[1] - 30}" font-size="{fs + 3}">{L["tas"]}</text>'
                 f'<text class="cd lab" x="{tas[0] - 6}" y="{tas[1] - 30 + fs + 4}" font-size="{cs}">TAS</text>')
    anchor_can = "end"
    parts.append(f'<text class="lbl lab" x="{can[0] + 8}" y="{can[1] + 30}" text-anchor="{anchor_can}" font-size="{fs}">{L["can"]}</text>'
                 f'<text class="cd lab" x="{can[0] + 8}" y="{can[1] + 30 + cs + 5}" text-anchor="{anchor_can}" font-size="{cs}">CAN</text>')
    if V["showurc"]:
        u = V["urc"]
        parts.append(f'<text class="lbl lab" x="{u[0]}" y="{u[1] - 18}" text-anchor="middle" font-size="{fs - 1}">{L["urc"]} <tspan class="cd" font-size="{cs}">URC</tspan></text>')
    if V["showivu"]:
        iv = V["ivu"]
        parts.append(f'<text class="lbl lab" x="{iv[0] + 10}" y="{iv[1] - 36}" text-anchor="end" font-size="{fs - 1}">{L["ivu"]}</text>'
                     f'<text class="cd lab" x="{iv[0] + 10}" y="{iv[1] - 36 + cs + 4}" text-anchor="end" font-size="{cs}">{L.get("ivu_code", "义乌")}</text>')
    kx, ky = V["km"]
    if variant == "m":
        parts.append(f'<text class="km lab" x="{kx}" y="{ky}" text-anchor="end"><tspan class="b" font-size="17">≈ 4 500 km</tspan></text>')
    else:
        parts.append(f'<text class="km lab" x="{kx}" y="{ky}" text-anchor="end"><tspan class="b">≈ 4 500 km</tspan></text>'
                     f'<text class="km lab" x="{kx}" y="{ky + 22}" text-anchor="end" font-size="13">{L["km"]}</text>')
    title = L["alt"]
    return (f'<svg class="v-{variant}" viewBox="0 0 {W} {H}" role="img" aria-label="{title}">'
            f'{"".join(parts)}</svg>')


def strip():
    return ('<div class="strip" aria-hidden="true"><svg viewBox="0 0 1000 80" preserveAspectRatio="none">'
            '<path class="arc" d="M-10 66 C 300 6, 700 6, 1010 66"/></svg>'
            '<svg class="pl" viewBox="0 0 640 230"><use href="#plane"/></svg></div>')
