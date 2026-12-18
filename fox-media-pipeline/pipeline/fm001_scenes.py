"""FM-001 · The Dyatlov Pass Incident · storyboard for INK NOIR (11 scenes, one per narration line).
Every scene: original procedural illustration in layers (depth for parallax), a camera move,
and timed animation driven by p (0..1 progress through the scene's narration).
"""
import json, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from ink import (CW, CH, W, H, CRIMSON, CRIMSON_HI, font, vnoise, ridge, roughen, hatch, paper, charcoal,
                 radial, layer, flat, spruce, figure, ink_line, wobble, text_typed, stamp)

SZ = (CW, CH)


def night_sky(rng, moon=(900, 640, 120), top=30, bottom=88):
    yy = np.linspace(0, 1, CH)[:, None]
    arr = top + (bottom - top) * yy + vnoise(CW, CH, 260, rng, 3) * 14 - 7
    if moon:
        mx, my, mr = moon
        arr = arr + radial(SZ, mx, my, mr * 5.5, 2.2) * 55
        yy2, xx2 = np.ogrid[:CH, :CW]
        disc = ((xx2 - mx) ** 2 + (yy2 - my) ** 2) < mr ** 2
        crater = vnoise(CW, CH, 40, rng, 2) * 28
        arr = np.where(disc, 222 - crater, arr)
    stars = rng.random((CH, CW)) > 0.9993
    arr = np.where(stars, 150 + rng.random((CH, CW)) * 60, arr)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def mountain_layer(rng, base_y, amp, val, hatch_val=None, light_side=1, n=129, peaks=None):
    r = ridge(n, rng, 0.58, 1.0)
    if peaks is not None:
        r = r + peaks
    xs = np.linspace(-40, CW + 40, n)
    ys = base_y - (r - r.min()) / (r.max() - r.min() + 1e-6) * amp
    m = Image.new("L", SZ, 0); d = ImageDraw.Draw(m)
    d.polygon(list(zip(xs, ys)) + [(CW + 40, CH), (-40, CH)], fill=255)
    m = roughen(m, rng, 1.4, 60)
    L = Image.new("L", SZ, val)
    if hatch_val is not None:  # moon-lit facets: hatch where slope faces the light
        lit = Image.new("L", SZ, 0); dl = ImageDraw.Draw(lit)
        for i in range(n - 1):
            if (ys[i + 1] - ys[i]) * light_side < 0:
                dl.polygon([(xs[i], ys[i]), (xs[i + 1], ys[i + 1]), (xs[i + 1], ys[i + 1] + amp * 0.5), (xs[i], ys[i] + amp * 0.3)], fill=255)
        lit = lit.filter(ImageFilter.GaussianBlur(25)).point(lambda v: 255 if v > 90 else 0)
        h = hatch(SZ, rng, angle=-50 * light_side, spacing=10, width=2, length=60)
        hm = ImageChops_mul(lit, h)
        L.paste(hatch_val, mask=hm)
        # rim light along the ridge line
        rim = Image.new("L", SZ, 0); dr = ImageDraw.Draw(rim)
        dr.line(wobble(list(zip(xs, ys + 3)), rng, 1.2, 20), fill=255, width=4)
        L.paste(min(255, hatch_val + 25), mask=rim)
    return layer(L, m), (xs, ys)


def ImageChops_mul(a, b):
    from PIL import ImageChops
    return ImageChops.multiply(a, b)


# ---------------------------------------------------------------- scenes
def s01_ridge(rng):
    sky = night_sky(rng, moon=(930, 560, 105))
    far, _ = mountain_layer(rng, 1050, 300, 66, hatch_val=125, light_side=-1)
    mid, _ = mountain_layer(rng, 1250, 240, 112, hatch_val=165, light_side=-1)
    # near ridge with the nine hikers walking along its crest
    n = 65; xs = np.linspace(-40, CW + 40, n)
    ys = 1180 - np.linspace(0, 110, n) + ridge(n, rng, 0.5, 1.0) * 14
    m = Image.new("L", SZ, 0); d = ImageDraw.Draw(m)
    d.polygon(list(zip(xs, ys)) + [(CW + 40, CH), (-40, CH)], fill=255)
    m = roughen(m, rng)
    L = Image.new("L", SZ, 14)
    snow = ImageChops_mul(hatch(SZ, rng, -12, 13, 2, length=80), m.filter(ImageFilter.GaussianBlur(0)))
    band = Image.new("L", SZ, 0); ImageDraw.Draw(band).polygon(list(zip(xs, ys)) + list(zip(xs[::-1], ys[::-1] + 120)), fill=255)
    L.paste(175, mask=ImageChops_mul(snow, band.filter(ImageFilter.GaussianBlur(30))))
    dl = ImageDraw.Draw(L); dm = ImageDraw.Draw(m)
    for i in range(9):
        fx = 330 + i * 80 + rng.normal(0, 6)
        fy = float(np.interp(fx, xs, ys)) + 4
        for dd in (dl, dm):
            figure(dd, fx, fy, 92 + rng.normal(0, 4), rng, fill=6 if dd is dl else 255, lean=0.08)
            slope = (float(np.interp(fx + 40, xs, ys)) - float(np.interp(fx - 40, xs, ys))) / 80
            dd.line([(fx - 46, fy + 2 - slope * 46), (fx + 50, fy + 2 + slope * 50)], fill=6 if dd is dl else 255, width=4)
    near = layer(L, m)
    return dict(layers=[(layer(sky, Image.new("L", SZ, 255)), 0.0), (far, 0.25), (mid, 0.5), (near, 1.0)],
                cam=((600, 1150, 1.0), (700, 1080, 1.16)), snow=1.0)


def s02_map(rng):
    gj = json.load(open("/tmp/geo/land50.geojson"))
    lat_top, ky = 76.75, 77.0
    kx = ky * math.cos(math.radians(62)); lon0 = 41.5
    P = lambda lon, lat: ((lon - lon0) * kx, (lat_top - lat) * ky)
    land = Image.new("L", SZ, 0); dl = ImageDraw.Draw(land)
    coast = Image.new("L", SZ, 0); dc = ImageDraw.Draw(coast)
    for f in gj["features"]:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in polys:
            ring = poly[0]
            if max(p[0] for p in ring) < 20 or min(p[0] for p in ring) > 100 or max(p[1] for p in ring) < 40:
                continue
            pts = [P(*p) for p in ring]
            dl.polygon(pts, fill=255)
            dc.line(pts + [pts[0]], fill=255, width=4)
    pap = paper(SZ, rng, 214)
    L = pap.copy()
    sea = Image.fromarray(255 - np.asarray(land))
    L.paste(150, mask=ImageChops_mul(sea, hatch(SZ, rng, 0, 11, 2, 0.8)))
    L.paste(40, mask=roughen(coast, rng, 0.8, 60))
    d = ImageDraw.Draw(L)
    for lon in range(45, 80, 5):  # graticule
        x, _ = P(lon, 60); d.line([(x, 0), (x, CH)], fill=165, width=1)
    for lat in range(50, 77, 5):
        _, y = P(60, lat); d.line([(0, y), (CW, y)], fill=165, width=1)
    for lat in np.arange(51.5, 68.5, 0.9):  # Ural range symbols
        lon = 59.0 + 1.2 * math.sin(lat * 0.9) + (lat - 60) * 0.12
        x, y = P(lon, lat); s = rng.uniform(16, 26)
        d.polygon([(x - s, y + s * 0.5), (x, y - s * 0.7), (x + s, y + s * 0.5)], fill=55)
        d.line([(x - s * 0.2, y + s * 0.4), (x + s * 0.4, y - s * 0.3)], fill=180, width=2)
    fT = font("SpecialElite-Regular.ttf", 40); fS = font("SpecialElite-Regular.ttf", 30)
    for txt, lon, lat in [("BARENTS SEA", 46, 72.5), ("KARA SEA", 66, 73.3), ("SVERDLOVSK", 61.4, 56.8)]:
        x, y = P(lon, lat); d.text((x, y), txt, font=fS, fill=60, anchor="mm")
    x, y = P(55.3, 64.8)
    lbl = Image.new("L", (520, 60), 0); ImageDraw.Draw(lbl).text((0, 5), "U R A L   M O U N T A I N S", font=fT, fill=255)
    lbl = lbl.rotate(78, expand=True)
    L.paste(45, (int(x - lbl.width / 2), int(y - lbl.height / 2)), lbl)
    sx, sy = P(60.6, 56.84); d.ellipse((sx - 7, sy - 7, sx + 7, sy + 7), fill=40)
    d.text((40, 60), "NORTHERN URALS · USSR · 1959", font=fT, fill=45)
    tx, ty = P(59.463, 61.755)
    return dict(layers=[(layer(L, Image.new("L", SZ, 255)), 1.0)], cam=((650, 1155, 1.0), (tx, ty + 80, 1.65)),
                target=(tx, ty), fT=fT)


def s02_dyn(sc, p, t, rng):
    tx, ty = sc["target"]
    C = Image.new("RGBA", (420, 420), (0, 0, 0, 0)); d = ImageDraw.Draw(C)
    prog = min(1, p / 0.45)
    if prog > 0:
        pts = [(210 + 120 * math.cos(a) + 4 * math.sin(a * 7), 210 + 110 * math.sin(a)) for a in np.linspace(-2.2, -2.2 + 2 * math.pi * 1.08 * prog, 80)]
        if len(pts) > 1:
            d.line(pts, fill=CRIMSON + (235,), width=9, joint="curve")
        d.ellipse((200, 200, 220, 220), fill=CRIMSON + (255,))
    out = [("C", C, (int(tx - 210), int(ty - 210)))]
    if p > 0.35:
        T = Image.new("LA", (640, 120), (0, 0)); dt = ImageDraw.Draw(T)
        text_typed(dt, (0, 0), "DYATLOV PASS", sc["fT"], (25, 255), (p - 0.35) / 0.3)
        text_typed(dt, (0, 56), "FEB 1959 · 9 HIKERS", sc["fT"], (25, 255), (p - 0.55) / 0.3)
        out.append((0, T, (int(tx - 170), int(ty + 135))))
    return out


def tent_shape(cx, by, w, h):
    return [(cx - w / 2, by), (cx - w * 0.38, by - h), (cx + w * 0.38, by - h * 1.04), (cx + w / 2, by)]


def s03_tent(rng):
    sky = night_sky(rng, moon=(250, 520, 80), top=22, bottom=70)
    slope_y = lambda x: 1050 + (x / CW) * 380
    m = Image.new("L", SZ, 0); d = ImageDraw.Draw(m)
    d.polygon([(-40, slope_y(-40) + 40)] + [(x, slope_y(x) + ridge(2, rng)[0] * 6) for x in range(0, CW + 60, 60)] + [(CW + 40, CH), (-40, CH)], fill=255)
    m = roughen(m, rng)
    snow = Image.fromarray(np.clip(150 + vnoise(CW, CH, 160, rng, 3) * 70 - 35, 0, 255).astype(np.uint8))
    snow.paste(90, mask=ImageChops_mul(hatch(SZ, rng, 20, 12, 2, length=70), Image.fromarray((radial(SZ, 650, 1700, 1500, 0.8) * 255).astype(np.uint8)).point(lambda v: 255 - v)))
    S = layer(snow, m)
    # the tent, half buried
    T = Image.new("L", SZ, 0); dT = ImageDraw.Draw(T)
    cx, by = 700, 1330
    shape = tent_shape(cx, by, 820, 330)
    dT.polygon(shape, fill=255); Tm = roughen(T, rng)
    TL = Image.new("L", SZ, 128)
    TL.paste(70, mask=ImageChops_mul(Tm, hatch(SZ, rng, -70, 14, 3, length=90)))
    dtl = ImageDraw.Draw(TL)
    for k in range(7):  # canvas folds
        x = cx - 330 + k * 110 + rng.normal(0, 10)
        ink_line(dtl, [(x, by - 300 + abs(x - cx) * 0.05), (x + rng.normal(0, 20), by)], rng, 3, 18)
    ink_line(dtl, [shape[1], shape[2]], rng, 7, 8)
    # snow drift over the lower half
    drift = Image.new("L", SZ, 0); dd = ImageDraw.Draw(drift)
    rr = ridge(17, rng, 0.5, 1.0)
    pts = [(cx - 520, by + 40)] + [(cx - 460 + i * 60, by - 110 + rr[i] * 14 + (i - 8) ** 2 * 1.6) for i in range(17)] + [(cx + 560, by + 60)]
    dd.polygon(pts + [(cx + 560, by + 200), (cx - 520, by + 200)], fill=255)
    drift = roughen(drift, rng)
    TL.paste(186, mask=drift); Tm = Image.fromarray(np.maximum(np.asarray(Tm), np.asarray(drift)))
    return dict(layers=[(layer(sky, Image.new("L", SZ, 255)), 0.0), (S, 0.6), (layer(TL, Tm), 1.0)],
                cam=((600, 1250, 1.0), (760, 1180, 1.28)), snow=1.6, cut=(cx + 120, by - 290, by - 70))


def s03_dyn(sc, p, t, rng):
    x, y0, y1 = sc["cut"]
    prog = max(0, min(1, (p - 0.35) / 0.4))
    if prog <= 0:
        return []
    r = np.random.default_rng(11)
    pts = [(x + r.normal(0, 7) + (yy - y0) * 0.08, yy) for yy in np.linspace(y0, y1, 26)]
    k = max(2, int(len(pts) * prog))
    gap = Image.new("LA", (240, 320), (0, 0)); dg = ImageDraw.Draw(gap)
    loc = [(px - x + 120, py - y0 + 20) for px, py in pts[:k]]
    for off in (-5, 5):
        dg.line([(a + off * prog, b) for a, b in loc], fill=(4, 255), width=6)
    C = Image.new("RGBA", (240, 320), (0, 0, 0, 0)); dc = ImageDraw.Draw(C)
    dc.line([(a - 9, b) for a, b in loc], fill=CRIMSON + (220,), width=3)
    return [(2, gap, (int(x - 120), int(y0 - 20))), ("C", C, (int(x - 120), int(y0 - 20)))]


def s04_tracks(rng):
    snow = Image.fromarray(np.clip(168 + (vnoise(CW, CH, 220, rng, 4) - 0.5) * 80, 0, 255).astype(np.uint8))
    ImageDraw.Draw(snow)
    snow.paste(120, mask=ImageChops_mul(hatch(SZ, rng, -8, 22, 2, length=120), Image.new("L", SZ, 120)))
    trees = Image.new("L", SZ, 0); dt = ImageDraw.Draw(trees)
    for _ in range(55):  # forest edge seen from above
        x, y, r = rng.uniform(-40, CW + 40), rng.uniform(1950, 2350), rng.uniform(45, 95)
        pts = [(x + r * (0.7 + 0.3 * rng.random()) * math.cos(a), y + r * (0.7 + 0.3 * rng.random()) * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 22)]
        dt.polygon(pts, fill=255)
    trees = roughen(trees, rng)
    L = snow.copy(); L.paste(14, mask=trees)
    trails = []
    for k in range(3):
        x = 470 + k * 170 + rng.normal(0, 20); pts = []
        for i in range(46):
            y = 180 + i * 40
            x += rng.normal(0, 5) + math.sin(i * 0.25 + k) * 4
            pts.append((x, y))
        trails.append(pts)
    return dict(layers=[(layer(L, Image.new("L", SZ, 255)), 1.0)], cam=((650, 900, 1.2), (650, 1450, 1.2)),
                trails=trails, snow=0.6)


def boot(d, x, y, side, a):
    d.ellipse((x - 11, y - 20, x + 11, y + 6), fill=(48, a))          # sole
    d.ellipse((x - 9, y + 8, x + 9, y + 22), fill=(48, a))            # heel
    for k in range(3):
        d.line([(x - 8, y - 12 + k * 8), (x + 8, y - 12 + k * 8)], fill=(110, a), width=2)  # tread


def sock(d, x, y, side, a):
    d.ellipse((x - 10, y - 18, x + 10, y + 18), fill=(118, int(a * 0.7)))
    d.ellipse((x - 6, y - 13, x + 6, y + 12), fill=(96, int(a * 0.6)))


def bare(d, x, y, side, a):
    d.ellipse((x - 8, y - 12, x + 8, y + 18), fill=(52, a))
    for k in range(5):
        d.ellipse((x - 10 + k * 4.5, y - 21 + abs(k - 1) * 1.5, x - 6 + k * 4.5, y - 17 + abs(k - 1) * 1.5), fill=(52, a))


def s04_dyn(sc, p, t, rng):
    im = Image.new("LA", SZ, (0, 0)); d = ImageDraw.Draw(im)
    prog = min(1, p / 0.85)
    kinds = [boot, sock, None]  # third trail: socks, with a short barefoot stretch
    for k, tr in enumerate(sc["trails"]):
        n = int(len(tr) * max(0, min(1, prog * 1.15 - k * 0.08)))
        for i, (x, y) in enumerate(tr[:n]):
            side = -1 if i % 2 else 1
            fn = kinds[k] or (bare if 14 <= i <= 24 else sock)
            fn(d, x + side * 14, y, side, 230)
    return [(0, im, (0, 0))]


def s05_inside(rng):
    out = Image.new("L", SZ, 10); m_out = Image.new("L", SZ, 255)
    o = np.asarray(out, np.float32) + vnoise(CW, CH, 200, rng, 2) * 18
    stars = rng.random((CH, CW)) > 0.9992
    out = Image.fromarray(np.clip(np.where(stars, 170, o), 0, 255).astype(np.uint8))
    walls = Image.new("L", SZ, 0); dw = ImageDraw.Draw(walls)
    cx = 660
    slit = [(cx - 30 + rng.normal(0, 10), y) for y in range(620, 1560, 40)]
    slit_r = [(x + 60 + rng.normal(0, 14) + 30 * math.sin((y - 620) / 940 * math.pi), y) for x, y in slit]
    dw.polygon([(-40, 0), (cx, 0)] + slit + [(cx, CH), (-40, CH)], fill=255)
    dw.polygon([(CW + 40, 0), (cx, 0)] + slit_r + [(cx, CH), (CW + 40, CH)], fill=255)
    walls = roughen(walls, rng)
    WL = Image.new("L", SZ, 70)
    WL.paste(105, mask=ImageChops_mul(walls, hatch(SZ, rng, 75, 16, 3, length=140)))
    dl = ImageDraw.Draw(WL)
    for k in range(9):
        x = rng.uniform(60, CW - 60)
        ink_line(dl, [(x, 0), (x + rng.normal(0, 120), CH)], rng, 4, 24)
    ink_line(dl, slit, rng, 6, 8); ink_line(dl, slit_r, rng, 6, 8)
    lx, ly = 300, 560  # hanging lantern
    ink_line(dl, [(lx, 0), (lx, ly - 60)], rng, 3, 10)
    dl.rectangle((lx - 32, ly - 60, lx + 32, ly + 50), fill=20); dl.rectangle((lx - 20, ly - 45, lx + 20, ly + 35), fill=235)
    glowA = Image.fromarray((radial(SZ, lx, ly, 1100, 1.1) * 150).astype(np.uint8))
    from PIL import ImageChops
    glowA = ImageChops.multiply(glowA, walls)
    return dict(layers=[(layer(out, m_out), 0.2), (layer(WL, walls), 1.0)], cam=((650, 1150, 1.0), (680, 1110, 1.42)),
                glowL=Image.new("L", SZ, 190), glowA=glowA)


def s05_dyn(sc, p, t, rng):
    flick = 0.78 + 0.14 * math.sin(t * 13.1) + 0.08 * math.sin(t * 31.7 + 1)
    g = sc["glowA"].point(lambda v, f=flick: int(v * f))
    return [(1, layer(sc["glowL"], g), (0, 0))]


def s06_doc(rng):
    desk = charcoal(SZ, rng, 24, 16)
    sheet = Image.new("L", SZ, 0); ds = ImageDraw.Draw(sheet)
    ds.polygon([(150, 300), (1150, 330), (1130, 1900), (170, 1880)], fill=255)
    sheet = roughen(sheet, rng, 1.0, 40)
    pap = paper(SZ, rng, 206)
    pap.paste(150, mask=ImageChops_mul(sheet, hatch(SZ, rng, 0, 64, 2, 0.5)).point(lambda v: v // 3))  # ruled lines
    L = desk.copy(); L.paste(pap, mask=sheet)
    d = ImageDraw.Draw(L)
    ink_line(d, [(170, 1100), (1140, 1110)], rng, 2, 150)  # fold crease
    fH = font("SpecialElite-Regular.ttf", 46); fB = font("SpecialElite-Regular.ttf", 40); fS = font("SpecialElite-Regular.ttf", 24)
    d.text((230, 380), "CRIMINAL CASE  ·  DYATLOV GROUP", font=fH, fill=30)
    d.text((230, 445), "SVERDLOVSK REGION  ·  1959", font=fB, fill=50)
    d.text((230, 1820), "ILLUSTRATIVE RECONSTRUCTION · NOT AN ORIGINAL DOCUMENT", font=fS, fill=90)
    lines = ["FINDINGS:", "— MAJOR CHEST FRACTURES", "— A SKULL FRACTURE", "— FEW EXTERNAL WOUNDS", "", "CAUSE OF DEATH:", "\"A COMPELLING NATURAL FORCE\""]
    for k in range(4):  # redaction bars
        y = 1450 + k * 70; ink = Image.new("L", SZ, 0)
        ImageDraw.Draw(ink).rectangle((230, y, 230 + rng.uniform(380, 820), y + 38), fill=255)
        L.paste(16, mask=roughen(ink, rng, 1.0, 50))
    return dict(layers=[(layer(L, Image.new("L", SZ, 255)), 1.0)], cam=((650, 1000, 1.12), (650, 1110, 1.14)),
                lines=lines, fB=fB, stamp=stamp("ARCHIVE 1959", font("Oswald.ttf", 70, "Bold"), rng, angle=-9))


def s06_dyn(sc, p, t, rng):
    im = Image.new("LA", (900, 560), (0, 0)); d = ImageDraw.Draw(im)
    n = len(sc["lines"])
    for i, ln in enumerate(sc["lines"]):
        text_typed(d, (0, i * 72), ln, sc["fB"], (22, 255), (p * 1.35 - i / n) * n / 1.6)
    out = [(0, im, (240, 600))]
    if p > 0.25:  # a hand-drawn crimson underline under the findings, drawn as they are read
        C = Image.new("RGBA", (760, 40), (0, 0, 0, 0)); dc = ImageDraw.Draw(C)
        w = int(700 * min(1, (p - 0.25) / 0.35))
        r = np.random.default_rng(2)
        if w > 4:
            dc.line([(10 + x, 20 + r.normal(0, 1.5)) for x in range(0, w, 20)] + [(10 + w, 20)], fill=CRIMSON + (220,), width=5)
        out.append(("C", C, (235, 772)))
    return out


def s07_board(rng):
    B = charcoal(SZ, rng, 40, 20)
    B.paste(28, mask=hatch(SZ, rng, 45, 7, 1, length=30).point(lambda v: v // 4))
    cards = [("MILITARY TEST?", 430, 560, -6), ("AVALANCHE?", 860, 760, 5), ("HURRICANE WIND?", 450, 1010, 3),
             ("INFRASOUND?", 850, 1230, -4), ("UNEXPLAINED", 620, 1450, -2)]
    f = font("SpecialElite-Regular.ttf", 44)
    imgs = []
    for txt, x, y, a in cards:
        w = int(f.getlength(txt)) + 90
        c = paper((w, 200), rng, 200, stains=False)
        dc = ImageDraw.Draw(c); dc.text((w // 2, 100), txt, font=f, fill=25, anchor="mm")
        dc.rectangle((0, 0, w - 1, 199), outline=120, width=2)
        ca = Image.new("L", (w, 200), 255)
        imgs.append((c.rotate(a, expand=True, resample=Image.BICUBIC, fillcolor=0), ca.rotate(a, expand=True), x, y))
    return dict(layers=[(layer(B, Image.new("L", SZ, 255)), 1.0)], cam=((600, 950, 1.1), (700, 1250, 1.06)),
                cards=imgs)


def s07_dyn(sc, p, t, rng):
    im = Image.new("LA", SZ, (0, 0)); C = Image.new("RGBA", SZ, (0, 0, 0, 0)); dc = ImageDraw.Draw(C)
    n = len(sc["cards"]); pins = []
    for i, (c, ca, x, y) in enumerate(sc["cards"]):
        a = max(0.0, min(1.0, (p - i * 0.13) / 0.08))
        if a <= 0:
            continue
        sh = Image.new("LA", c.size, (0, 0)); sh.putalpha(ca.point(lambda v, a=a: int(v * 0.5 * a)))
        im.paste(sh, (x - c.width // 2 + 14, y - c.height // 2 + 18), sh)
        cl = layer(c, ca.point(lambda v, a=a: int(v * a)))
        im.paste(cl, (x - c.width // 2, y - c.height // 2), cl)
        pins.append((x, y - c.height // 2 + 22))
        dc.ellipse((x - 11, pins[-1][1] - 11, x + 11, pins[-1][1] + 11), fill=CRIMSON_HI + (255,))
    for (x0, y0), (x1, y1) in zip(pins, pins[1:]):
        sag = 40
        pts = [(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u + sag * math.sin(math.pi * u)) for u in np.linspace(0, 1, 20)]
        dc.line(pts, fill=CRIMSON + (230,), width=4)
    return [(0, im, (0, 0)), ("C", C, (0, 0))]


def diagram_base(rng):
    L = paper(SZ, rng, 214)
    d = ImageDraw.Draw(L)
    grid = Image.new("L", SZ, 0); dg = ImageDraw.Draw(grid)
    for x in range(0, CW, 50):
        dg.line([(x, 0), (x, CH)], fill=60)
    for y in range(0, CH, 50):
        dg.line([(0, y), (CW, y)], fill=60)
    L.paste(170, mask=grid)
    f = font("SpecialElite-Regular.ttf", 40); fs = font("SpecialElite-Regular.ttf", 30)
    d.text((230, 440), "FIG. 1 — SLAB AVALANCHE HYPOTHESIS", font=f, fill=35)
    d.text((230, 492), "after Gaume & Puzrin (2021)", font=fs, fill=70)
    d.text((230, 1800), "SCHEMATIC · NOT TO SCALE", font=fs, fill=90)
    return L, f, fs


def slope_pts():
    return [(80, 700), (1220, 1500)]


def s08_diagram(rng):
    L, f, fs = diagram_base(rng)
    (x0, y0), (x1, y1) = slope_pts()
    k = (y1 - y0) / (x1 - x0)
    Y = lambda x: y0 + k * (x - x0)
    return dict(layers=[(layer(L, Image.new("L", SZ, 255)), 1.0)], cam=((650, 1050, 1.08), (650, 1120, 1.18)),
                Y=Y, f=f, fs=fs, k=k)


def draw_cross_section(d, C, sc, reveal, slide, rng):
    Y, k = sc["Y"], sc["k"]
    xmax = 80 + 1140 * reveal
    xs = np.arange(80, xmax, 20)
    if len(xs) < 2:
        return
    r = np.random.default_rng(5)
    # ground
    d.line(wobble([(x, Y(x) + 170) for x in xs], r, 1.2, 40), fill=(20, 255), width=6)
    # snowpack layers
    for off, w in ((0, 6), (60, 3), (110, 3)):
        d.line(wobble([(x, Y(x) + off) for x in xs], r, 1.0, 40), fill=(30, 255), width=w)
    # hatch weak layer
    for x in xs[::2]:
        d.line([(x, Y(x) + 64), (x + 14, Y(x) + 104)], fill=(70, 255), width=2)
    # tent cut into the slope (shelf)
    tx = 760
    if xmax > tx + 120:
        d.polygon([(tx - 110, Y(tx - 110)), (tx + 110, Y(tx - 110)), (tx + 110, Y(tx + 110))], fill=(214, 255))
        d.line([(tx - 110, Y(tx - 110)), (tx + 110, Y(tx - 110)), (tx + 110, Y(tx + 110))], fill=(20, 255), width=5)
        ty = Y(tx - 110)
        d.polygon([(tx - 80, ty), (tx - 20, ty - 70), (tx + 40, ty - 70), (tx + 95, ty)], fill=(60, 255))
        d.text((tx - 20, ty + 190), "TENT, DUG INTO", font=sc["fs"], fill=(30, 255))
        d.text((tx - 20, ty + 228), "THE SLOPE", font=sc["fs"], fill=(30, 255))
    # slab above the cut (moves with `slide`)
    if xmax > 600:
        sx0, sx1 = 330 + slide * 300, 640 + slide * 300
        dy = slide * 300 * k
        poly = [(sx0, Y(sx0)), (sx1, Y(sx1)), (sx1, Y(sx1) + 60), (sx0, Y(sx0) + 60)]
        poly = [(x, y + 0) for x, y in poly]
        d.polygon(poly, fill=(150, 255))
        d.line(poly + [poly[0]], fill=(15, 255), width=5)
        d.text((sx0 + 10, Y(sx0) - 70), "SNOW SLAB", font=sc["fs"], fill=(25, 255))
        if slide > 0.02:
            ImageDraw.Draw(C).line([(330, Y(330) - 10), (330, Y(330) + 64)], fill=CRIMSON_HI + (255,), width=7)


def s08_dyn(sc, p, t, rng):
    im = Image.new("LA", SZ, (0, 0)); C = Image.new("RGBA", SZ, (0, 0, 0, 0))
    draw_cross_section(ImageDraw.Draw(im), C, sc, min(1, p / 0.7), 0.0, rng)
    if p > 0.6:
        ImageDraw.Draw(im).text((230, 540), "2021", font=font("Oswald.ttf", 150, "Bold"), fill=(25, int(255 * min(1, (p - 0.6) / 0.1))))
    return [(0, im, (0, 0)), ("C", C, (0, 0))]


def s09_slide(rng):
    sky = night_sky(rng, moon=(1050, 420, 70), top=24, bottom=60)
    Y = lambda x: 520 + x * 0.95  # steep slope, falls to the right
    m = Image.new("L", SZ, 0); d = ImageDraw.Draw(m)
    d.polygon([(-40, Y(-40))] + [(x, Y(x) + math.sin(x / 90) * 10) for x in range(0, CW + 80, 40)] + [(CW + 40, CH), (-40, CH)], fill=255)
    m = roughen(m, rng)
    snow = Image.fromarray(np.clip(140 + (vnoise(CW, CH, 180, rng, 3) - 0.5) * 60, 0, 255).astype(np.uint8))
    snow.paste(95, mask=ImageChops_mul(hatch(SZ, rng, 43, 12, 2, length=90), Image.new("L", SZ, 150)))
    dl = ImageDraw.Draw(snow)
    # tent shelf cut into the slope + tent silhouette
    tx = 520; ty = Y(tx)
    yf = Y(tx + 130)  # shelf floor dug into the slope
    dl.polygon([(tx - 120, Y(tx - 120)), (tx - 120, yf), (tx + 130, yf)], fill=34)
    ink_line(dl, [(tx - 120, Y(tx - 120)), (tx - 120, yf), (tx + 130, yf)], rng, 4, 8)
    dl.polygon([(tx - 100, yf), (tx - 60, yf - 95), (tx + 40, yf - 98), (tx + 85, yf)], fill=128)
    dl.polygon([(tx - 100, yf), (tx - 60, yf - 95), (tx - 40, yf)], fill=70)
    ink_line(dl, [(tx - 60, yf - 95), (tx + 40, yf - 98)], rng, 5, 10)
    # forest edge far downslope
    trees = Image.new("L", SZ, 0); dt = ImageDraw.Draw(trees)
    for k in range(16):
        x = 760 + k * 38 + rng.normal(0, 10); yb = Y(x) + 30
        spruce(dt, x, yb, rng.uniform(220, 360), rng, fill=255)
    L = snow; L.paste(10, mask=roughen(trees, rng, 1.0, 60))
    # tracks from the tent toward the trees
    tr = [(tx + 150 + i * 22 + rng.normal(0, 4), Y(tx + 150 + i * 22) - 6 + rng.normal(0, 3)) for i in range(34)]
    for i, (x, y) in enumerate(tr):
        dl.ellipse((x - 8, y - 4, x + 8, y + 4), fill=40)
    cam = [(0.0, (430, 780, 1.45)), (0.45, (470, 820, 1.4)), (1.0, (900, 1320, 1.2))]
    return dict(layers=[(layer(sky, Image.new("L", SZ, 255)), 0.0), (layer(L, m), 1.0)], cam=cam, Y=Y, tx=tx, snow=0.8)


def s09_dyn(sc, p, t, rng):
    Y, tx = sc["Y"], sc["tx"]
    im = Image.new("LA", SZ, (0, 0)); d = ImageDraw.Draw(im)
    C = Image.new("RGBA", SZ, (0, 0, 0, 0)); dc = ImageDraw.Draw(C)
    ease = lambda u: u * u * (3 - 2 * u)
    crack = min(1, p / 0.12)
    slide = ease(max(0, min(1, (p - 0.12) / 0.3)))
    x0, x1 = 120 + slide * 230, 380 + slide * 230
    slab = [(x0, Y(x0) - 6), (x1, Y(x1) - 6), (x1 + 10, Y(x1) + 52), (x0 + 10, Y(x0) + 52)]
    d.polygon(slab, fill=(200, 255)); d.line(slab + [slab[0]], fill=(20, 255), width=4)
    if crack > 0:
        cx = 160; pts = [(cx + 6 * math.sin(k), Y(cx) - 8 + k * 7) for k in range(int(7 * crack) + 1)]
        if len(pts) > 1:
            dc.line(pts, fill=CRIMSON_HI + (255,), width=6)
    if 0.12 < p < 0.6:  # powder thrown up by the moving slab
        r = np.random.default_rng(int(t * 60))
        for _ in range(40):
            px = x1 + r.normal(0, 40); py = Y(px) - abs(r.normal(0, 30)) * slide
            d.ellipse((px - 3, py - 3, px + 3, py + 3), fill=(225, 200))
    return [(1, im, (0, 0)), ("C", C, (0, 0))]


def s10_mountain(rng):
    sky = night_sky(rng, moon=(650, 560, 150), top=26, bottom=80)
    peak = np.exp(-((np.linspace(-1, 1, 129)) ** 2) / 0.18) * 2.2
    mtn, _ = mountain_layer(rng, 1650, 760, 12, hatch_val=70, light_side=1, peaks=peak)
    fogs = []
    for k in range(2):
        n = vnoise(CW, CH, 220, rng, 3)
        band = np.exp(-((np.linspace(0, 1, CH)[:, None] - (0.62 + k * 0.1)) / 0.06) ** 2)
        a = np.clip((n - 0.35) * 1.6, 0, 1) * band * 200
        fogs.append((layer(Image.new("L", SZ, 120), Image.fromarray(a.astype(np.uint8))), 0.6 + k * 0.35))
    fT = font("SpecialElite-Regular.ttf", 36)
    return dict(layers=[(layer(sky, Image.new("L", SZ, 255)), 0.0), (mtn, 0.5)] + fogs, cam=((650, 1150, 1.28), (650, 1150, 1.02)),
                fT=fT, stamp=stamp("DISPUTED", font("Oswald.ttf", 120, "Bold"), rng, angle=-7), snow=0.5)


def s10_dyn(sc, p, t, rng):
    T = Image.new("LA", (1100, 140), (0, 0)); d = ImageDraw.Draw(T)
    text_typed(d, (0, 0), "KHOLAT SYAKHL", sc["fT"], (210, 255), p / 0.3)
    text_typed(d, (0, 64), "\"DEAD MOUNTAIN\" IN THE MANSI LANGUAGE", sc["fT"], (180, 255), (p - 0.2) / 0.35)
    out = [(len(sc["layers"]) - 1, T, (250, 1790))]
    if p > 0.5:
        st = sc["stamp"]; a = min(1, (p - 0.5) / 0.05)
        s2 = st.resize((int(st.width * (1.5 - 0.5 * a)), int(st.height * (1.5 - 0.5 * a))))
        out.append(("C", s2, (int(650 - s2.width / 2), int(1080 - s2.height / 2))))
    return out


def s11_end(rng):
    L = charcoal(SZ, rng, 26, 18)
    L = Image.fromarray(np.clip(np.asarray(L, np.float32) + radial(SZ, 650, 1050, 700, 2) * 30, 0, 255).astype(np.uint8))
    f = font("Oswald.ttf", 260, "Bold")
    m = Image.new("L", SZ, 0); d = ImageDraw.Draw(m)
    d.text((650, 880), "DARK", font=f, fill=255, anchor="mm"); d.text((650, 1150), "TRACE", font=f, fill=255, anchor="mm")
    m = roughen(m, rng, 1.2, 80)
    holes = Image.fromarray(((rng.random((CH, CW)) > 0.86) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    from PIL import ImageChops
    m = ImageChops.subtract(m, holes)
    L.paste(214, mask=m)
    fs = font("SpecialElite-Regular.ttf", 44)
    ImageDraw.Draw(L).text((650, 1420), "CASE 001 · DYATLOV PASS", font=fs, fill=120, anchor="mm")
    ImageDraw.Draw(L).text((650, 1490), "NEXT CASE SOON", font=fs, fill=120, anchor="mm")
    return dict(layers=[(layer(L, Image.new("L", SZ, 255)), 1.0)], cam=((650, 1150, 1.08), (650, 1150, 1.0)))


def s11_dyn(sc, p, t, rng):
    C = Image.new("RGBA", (900, 60), (0, 0, 0, 0)); d = ImageDraw.Draw(C)
    w = int(780 * min(1, p / 0.5))
    if w > 4:
        d.rectangle((60, 10, 60 + w, 46), fill=CRIMSON + (240,))
    return [("C", C, (200, 1280))]


SCENES = [
    (s01_ridge, None), (s02_map, s02_dyn), (s03_tent, s03_dyn), (s04_tracks, s04_dyn), (s05_inside, s05_dyn),
    (s06_doc, s06_dyn), (s07_board, s07_dyn), (s08_diagram, s08_dyn), (s09_slide, s09_dyn),
    (s10_mountain, s10_dyn), (s11_end, s11_dyn),
]

STORYBOARD = [
    ("01 Nine hikers", "Nine ink silhouettes on skis cross a moonlit ridge; layered mountains in parallax.", "Slow push-in and drift right, z 1.00→1.14; snowfall."),
    ("02 Map", "Hand-inked map of the Northern Urals on aged paper (Natural Earth coastline), mountain symbols.", "Zoom 1.0→1.65 onto the pass; crimson circle drawn by hand; typed label."),
    ("03 Tent", "Half-buried tent on a moonlit slope.", "Push-in z 1.00→1.28; the cut opens from inside, traced in crimson."),
    ("04 Footprints", "Top-down snow slope, three trails: boot prints, sock prints, and a short barefoot stretch, leading to the forest edge.", "Camera tilts down the slope as prints appear step by step."),
    ("05 Inside", "Inside the tent: hatched canvas walls, the slit opens onto black night, flickering lantern.", "Dolly toward the slit z 1.00→1.42; light flicker."),
    ("06 Archive", "Typed case sheet (marked as reconstruction), redaction bars.", "Pan down the page as lines type themselves; crimson hand-drawn underline under the findings."),
    ("07 Theories", "Evidence board: five typed cards pinned, crimson string.", "Diagonal pan; cards pin in one by one; string connects them."),
    ("08 Study", "Engineering-style cross-section on graph paper: slope, snowpack, tent shelf, slab.", "Diagram draws itself left to right; '2021' appears."),
    ("09 Reconstruction", "Moonlit side view illustrating the POSSIBLE slab-avalanche mechanism proposed in 2021 (a possible explanation of some injuries): crimson crack, slab slides onto the tent shelf; then tracks lead away to the forest edge.", "Two-part move: hold on the slab, then follow the tracks to the dark tree line. The second part marks what the 2021 model does NOT establish: the full sequence of events after the evacuation."),
    ("10 Dead Mountain", "Kholat Syakhl under a huge moon, two fog layers drifting.", "Pull-out z 1.28→1.02; typed name; crimson DISPUTED verdict stamp."),
    ("11 End card", "DARK TRACE ink wordmark, crimson trace line.", "Slow settle; line draws under the logo."),
]
