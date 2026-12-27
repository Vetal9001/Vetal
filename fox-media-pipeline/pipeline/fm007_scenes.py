"""FM-007 — The star that went silent (GJ 725A radio signal). Original procedural INK NOIR scenes.

Ten scenes, one per narration line of FM-007A/FM-007B. Scenes 8 (MY READ) and 10 (OPEN FILE)
are stand-in frames: in the combined pipeline they are replaced by the reusable NOCT 3D shots.
No third-party imagery; the star, chart and graphs are drawn here.
"""
import numpy as np
from PIL import Image, ImageDraw
from ink import CW, CH, font, paper, charcoal, radial, layer, stamp

SZ = (CW, CH)
F_HUGE = font("Oswald.ttf", 170, "Bold")
F_TITLE = font("Oswald.ttf", 112, "Bold")
F_LABEL = font("SpecialElite-Regular.ttf", 50)
F_SMALL = font("SpecialElite-Regular.ttf", 36)
F_STAMP = font("Oswald.ttf", 96, "Bold")
MID = CH // 2


def title(d, text, y, maxw=0.62, size=112, fill=225):
    """Header that always fits inside the safe width, even after the camera push-in."""
    while size > 60:
        f = font("Oswald.ttf", size, "Bold")
        if d.textlength(text, font=f) <= CW * maxw:
            break
        size -= 6
    d.text((CW / 2, y), text, font=f, fill=fill, anchor="mm", stroke_width=2, stroke_fill=10)


def finish(L, cam):
    return dict(layers=[(layer(L, Image.new("L", SZ, 255)), 1.0)], cam=cam)


def sky(rng, val=16, n=260):
    L = charcoal(SZ, rng, val, 12)
    a = np.asarray(L, np.float32) + radial(SZ, CW * 0.5, CH * 0.42, CH * 0.6, 2.0) * 16
    L = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(L)
    for _ in range(n):
        x, y = rng.integers(0, CW), rng.integers(150, CH - 150)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        d.ellipse((x - r, y - r, x + r, y + r), fill=int(rng.integers(110, 200)))
    return L, d


def star(d, x, y, r, fill=236, rays=True, la=False):
    c = (lambda v: (v, 255)) if la else (lambda v: v)
    for k in range(5, 0, -1):
        rr = r * (1 + k * 0.55)
        d.ellipse((x - rr, y - rr, x + rr, y + rr), fill=c(int(40 + (6 - k) * 18)))
    d.ellipse((x - r, y - r, x + r, y + r), fill=fill)
    if rays:
        d.line((x - r * 4, y, x + r * 4, y), fill=c(200), width=3)
        d.line((x, y - r * 4, x, y + r * 4), fill=c(200), width=3)


def grid(d, x0, y0, x1, y1, step, fill=70):
    for x in range(x0, x1 + 1, step):
        d.line((x, y0, x, y1), fill=fill, width=2)
    for y in range(y0, y1 + 1, step):
        d.line((x0, y, x1, y), fill=fill, width=2)


def crimson_at(img, cx, cy):
    return ("C", img, (int(cx - img.width / 2), int(cy - img.height / 2)))


def when(p0):
    """Dyn helper: show a crimson stamp from narration progress p0 on."""
    def dyn(sc, p, t, _):
        return [crimson_at(sc["stamp"], *sc["stamp_xy"])] if p >= p0 else []
    return dyn


# 1 — the hook: one spike on a flat radio trace
def s01_signal(rng):
    L, d = sky(rng, 14)
    y = MID - 40
    pts = []
    for x in range(110, CW - 110, 6):
        jitter = rng.normal(0, 4)
        spike = 520 * np.exp(-((x - 700) / 22.0) ** 2)
        pts.append((x, y - spike + jitter))
    d.line((110, y + 60, CW - 110, y + 60), fill=80, width=2)
    title(d, "ONE SIGNAL", 431, maxw=0.62, size=160, fill=232)
    d.text((CW / 2, 1600), "RECORDED DECEMBER 2020", font=F_LABEL, fill=200, anchor="mm")
    sc = finish(L, ((650, MID - 120, 1.10), (650, MID - 150, 1.22)))
    sc["stamp"] = stamp("THEN SILENCE", F_STAMP, rng); sc["stamp_xy"] = (CW / 2, 1262)
    sc["trace"] = pts
    return sc


# 2 — case folder FILE 07
def s02_file(rng):
    L = paper(SZ, rng, base=176); d = ImageDraw.Draw(L)
    d.polygon([(150, 520), (560, 520), (620, 610), (CW - 150, 610), (CW - 150, 1820), (150, 1820)], fill=150, outline=40)
    d.rectangle((150, 610, CW - 150, 1820), outline=40, width=8)
    d.text((CW / 2, 820), "CASE FILE", font=F_LABEL, fill=40, anchor="mm")
    d.text((CW / 2, 1000), "07", font=F_HUGE, fill=28, anchor="mm")
    d.text((CW / 2, 1180), "RECORDED 2020. TRACED 2026.", font=F_SMALL, fill=45, anchor="mm")
    sc = finish(L, ((650, 1150, 1.0), (650, 1130, 1.14)))
    sc["stamp"] = stamp("OPEN", F_STAMP, rng, angle=-10); sc["stamp_xy"] = (CW / 2, 1340)
    return sc


# 3 — star chart, the signal sits on an empty point
def s03_map(rng):
    L, d = sky(rng, 18, 140)
    grid(d, 150, 650, CW - 150, 1720, 150)
    for _ in range(18):
        x, y = rng.integers(200, CW - 200), rng.integers(560, 1680)
        if abs(x - 650) < 160 and abs(y - 1100) < 160:
            continue
        d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=190)
    for a in range(0, 360, 20):
        t0, t1 = np.radians(a), np.radians(a + 11)
        d.arc((530, 980, 770, 1220), a, a + 11, fill=230, width=6)
    d.line((650, 1050, 650, 1150), fill=230, width=3); d.line((600, 1100, 700, 1100), fill=230, width=3)
    title(d, "WHERE IT CAME FROM", 540)
    sc = finish(L, ((650, 1100, 1.0), (650, 1100, 1.25)))
    sc["stamp"] = stamp("NO SOURCE", F_STAMP, rng, angle=-6); sc["stamp_xy"] = (650, 1290)
    return sc


# 4 — the star drifts: dotted path across the chart
def path_pts():
    return [(260 + i * 34, 1500 - i * 26) for i in range(12)]


def s04_moved(rng):
    L, d = sky(rng, 18, 140)
    grid(d, 150, 700, CW - 150, 1720, 150, fill=58)
    pts = path_pts()
    x, y = pts[-1]
    d.text((pts[0][0] + 30, pts[0][1] - 70), "THEN", font=F_SMALL, fill=170, anchor="mm")
    d.text((x + 120, y - 70), "NOW", font=F_SMALL, fill=210, anchor="mm")
    title(d, "HAD THE STAR MOVED?", 606)
    return finish(L, ((560, 1250, 1.05), (640, 1180, 1.22)))


def d04_moved(sc, p, t, _):
    """The star walks: dots appear one by one, the star sits on the newest one."""
    pts = path_pts(); n = max(1, min(len(pts), int(1 + p * 1.25 * len(pts))))
    x0, y0 = 150, 1050
    im = Image.new("LA", (700, 600), (0, 0)); d = ImageDraw.Draw(im)
    for k, (x, y) in enumerate(pts[:n - 1]):
        r = 6 + k
        d.ellipse((x - x0 - r, y - y0 - r, x - x0 + r, y - y0 + r), fill=(int(90 + k * 10), 255))
    x, y = pts[n - 1]
    star(d, x - x0, y - y0, 22, fill=(236, 255), la=True)
    return [(0, im, (x0, y0))]


# 5 — follow the path: the signal lands on the star
def s05_match(rng):
    L, d = sky(rng, 18, 140)
    grid(d, 150, 850, CW - 150, 1720, 150, fill=58)
    pts = path_pts()
    for k, (x, y) in enumerate(pts[:-1]):
        d.ellipse((x - 4, y - 4, x + 4, y + 4), fill=120)
    x, y = pts[-1]; star(d, x, y, 22)
    d.ellipse((x - 120, y - 120, x + 120, y + 120), outline=230, width=7)
    title(d, "FOLLOW ITS PATH", 736, maxw=0.55)
    sc = finish(L, ((620, 1200, 1.1), (x, y + 60, 1.30)))
    sc["stamp"] = stamp("MATCH", F_STAMP, rng, angle=-8); sc["stamp_xy"] = (x, y + 230)
    return sc


# 6 — a calm star: flare record almost flat
def s06_calm(rng):
    L, d = sky(rng, 16, 120)
    star(d, CW / 2, 720, 46)
    d.rectangle((170, 1060, CW - 170, 1320), outline=120, width=5)
    pts = [(x, 1270 - abs(rng.normal(0, 6))) for x in range(190, CW - 190, 8)]
    d.line(pts, fill=215, width=5)
    d.text((210, 1090), "FLARES", font=F_SMALL, fill=170)
    title(d, "A CALM STAR", 391)
    return finish(L, ((650, 1050, 1.0), (650, 1000, 1.15)))


# 7 — three possible answers
def s07_three(rng):
    L = paper(SZ, rng, base=182); d = ImageDraw.Draw(L)
    d.text((CW / 2, 430), "THREE ANSWERS", font=F_TITLE, fill=28, anchor="mm")
    rows = [("A", "A RARE BURST"), ("B", "THE KNOWN PLANET, TOO CLOSE"), ("C", "A GIANT PLANET NOBODY HAS SEEN")]
    for i, (k, txt) in enumerate(rows):
        y = 600 + i * 260
        d.rectangle((150, y, CW - 150, y + 210), fill=200, outline=35, width=7)
        d.text((230, y + 105), k, font=F_TITLE, fill=30, anchor="mm")
        d.text((320, y + 105), txt, font=F_SMALL, fill=40, anchor="lm")
    return finish(L, ((650, 1000, 1.0), (650, 1060, 1.12)))


# 8 — MY READ (stand-in for the NOCT close-up)
def s08_my_read(rng):
    L, d = sky(rng, 12, 60)
    d.text((CW / 2, 860), "MY READ:", font=F_TITLE, fill=200, anchor="mm")
    d.text((CW / 2, 1060), "A PLANET", font=F_HUGE, fill=236, anchor="mm", stroke_width=3, stroke_fill=10)
    d.text((CW / 2, 1240), "Prove me wrong.", font=F_LABEL, fill=160, anchor="mm")
    return finish(L, ((650, 1060, 1.0), (650, 1060, 1.1)))


# 9 — the test: every eleven days
def s09_test(rng):
    L = paper(SZ, rng, base=180); d = ImageDraw.Draw(L)
    d.text((CW / 2, 430), "THE TEST", font=F_TITLE, fill=28, anchor="mm")
    x0, y0, s = 230, 620, 120
    for n in range(35):
        cx, cy = x0 + (n % 7) * s, y0 + (n // 7) * s
        d.rectangle((cx, cy, cx + s - 12, cy + s - 12), outline=60, width=3)
        d.text((cx + 16, cy + 12), str(n + 1), font=F_SMALL, fill=55)
    d.text((CW / 2, 1290), "EVERY 11 DAYS?", font=F_TITLE, fill=26, anchor="mm")
    return finish(L, ((650, 1000, 1.0), (650, 1000, 1.12)))


# 10 — open file (stand-in for the NOCT outro)
def s10_end(rng):
    L, d = sky(rng, 12, 80)
    d.text((CW / 2, 820), "FILE 07", font=F_TITLE, fill=210, anchor="mm")
    d.text((CW / 2, 1010), "STAYS OPEN", font=F_HUGE, fill=232, anchor="mm", stroke_width=3, stroke_fill=10)
    d.text((CW / 2, 1220), "A, B OR C?", font=F_LABEL, fill=190, anchor="mm")
    return finish(L, ((650, 1010, 1.0), (650, 1010, 1.06)))


def d01_signal(sc, p, t, _):
    """The trace draws itself left to right; the spike lands, then the stamp."""
    pts = sc["trace"]; q = min(1.0, p * 1.8)
    n = max(2, int(q * len(pts)))
    y0 = 560
    im = Image.new("LA", (CW, 700), (0, 0)); d = ImageDraw.Draw(im)
    d.line([(x, y - y0) for x, y in pts[:n]], fill=(228, 255), width=7)
    out = [(0, im, (0, y0))]
    if p >= 0.55:
        out.append(crimson_at(sc["stamp"], *sc["stamp_xy"]))
    return out


def d09_test(sc, p, t, _):
    """Every eleventh day gets circled, one after another."""
    x0, y0, s = 230, 620, 120
    im = Image.new("LA", (CW, 700), (0, 0)); d = ImageDraw.Draw(im); any_ = False
    for i, n in enumerate((0, 11, 22, 33)):
        if p >= 0.12 + i * 0.18:
            cx, cy = x0 + (n % 7) * s, y0 + (n // 7) * s
            Y = 600
            d.ellipse((cx - 6, cy - 6 - Y, cx + s - 6, cy + s - 6 - Y), outline=(20, 255), width=8); any_ = True
    return [(0, im, (0, 600))] if any_ else []


SCENES = [(s01_signal, d01_signal), (s02_file, when(0.2)), (s03_map, when(0.6)), (s04_moved, d04_moved), (s05_match, when(0.55)),
          (s06_calm, None), (s07_three, None), (s08_my_read, None), (s09_test, d09_test), (s10_end, None)]
