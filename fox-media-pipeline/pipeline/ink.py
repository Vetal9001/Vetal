"""DARK TRACE · INK NOIR drawing engine (own procedural illustration, no third-party imagery).

Everything is drawn in luminance (0 = ink, 255 = paper light) on a large canvas, then mapped
through the brand duotone (ink #121110 -> charcoal #141414 -> cold grey #6E7680 -> aged paper #D8CBB0).
Muted crimson #8A1C1C is a separate accent layer.
"""
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

W, H = 1080, 1920
CW, CH = 1300, 2310          # scene canvas (camera headroom)
FONTS = os.path.join(os.environ.get("FOX_MEDIA_FONTS", "/mnt/project-files/fox-media/brand/fonts/"), "")
CRIMSON = (138, 28, 28)
CRIMSON_HI = (168, 36, 36)


def font(name, size, var=None):
    f = ImageFont.truetype(FONTS + name, size)
    if var:
        try:
            f.set_variation_by_name(var)
        except Exception:
            pass
    return f


def duotone_lut():
    stops = [(0, (12, 11, 10)), (40, (28, 28, 30)), (95, (66, 70, 77)), (150, (112, 119, 128)), (215, (216, 203, 176)), (255, (234, 224, 204))]
    lut = [[], [], []]
    for v in range(256):
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= v <= b:
                f = (v - a) / (b - a)
                for c in range(3):
                    lut[c].append(int(ca[c] + (cb[c] - ca[c]) * f))
                break
    return lut


def vnoise(w, h, cell, rng, octaves=1):
    out = np.zeros((h, w), np.float32); amp = 1.0; tot = 0
    for o in range(octaves):
        c = max(2, cell // (2 ** o))
        small = rng.random((h // c + 2, w // c + 2)).astype(np.float32)
        im = Image.fromarray((small * 255).astype(np.uint8)).resize((w + 2 * c, h + 2 * c), Image.BICUBIC)
        out += amp * np.asarray(im, np.float32)[c:c + h, c:c + w] / 255
        tot += amp; amp *= 0.5
    return out / tot


def ridge(n, rng, rough=0.55, amp=1.0):
    pts = np.zeros(n); step = n - 1; a = amp
    pts[0], pts[-1] = rng.uniform(-a, a), rng.uniform(-a, a)
    while step > 1:
        half = step // 2
        for i in range(half, n - 1, step):
            pts[i] = (pts[i - half] + pts[min(i + half, n - 1)]) / 2 + rng.uniform(-a, a)
        a *= rough; step = half
    return pts


def roughen(mask, rng, blur=1.6, amt=70):
    """Ink-bleed edge: blur, add grainy noise, threshold."""
    m = np.asarray(mask.filter(ImageFilter.GaussianBlur(blur)), np.int16)
    nz = rng.integers(-amt, amt, m.shape, dtype=np.int16)
    return Image.fromarray(((m + nz) > 128).astype(np.uint8) * 255)


def wobble(pts, rng, amp=2.0, seg=14):
    out = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(x1 - x0, y1 - y0) / seg))
        for k in range(n):
            t = k / n
            out.append((x0 + (x1 - x0) * t + rng.normal(0, amp), y0 + (y1 - y0) * t + rng.normal(0, amp)))
    out.append(pts[-1])
    return out


def ink_line(draw, pts, rng, width=4, fill=10, amp=1.6, passes=2):
    for p in range(passes):
        w = wobble(pts, rng, amp)
        draw.line(w, fill=fill, width=max(1, int(width * (1 - 0.3 * p))), joint="curve")


def hatch(size, rng, angle=-35, spacing=9, width=2, jitter=1.2, length=None):
    """Return L mask of hand-drawn parallel hatch strokes covering `size`."""
    w, h = size
    diag = int(math.hypot(w, h)) + 40
    im = Image.new("L", (diag, diag), 0); d = ImageDraw.Draw(im)
    y = 0
    while y < diag:
        if length:
            x = rng.uniform(-length, 0)
            while x < diag:
                L = length * rng.uniform(0.5, 1.2)
                d.line(wobble([(x, y), (x + L, y + rng.normal(0, 1))], rng, jitter, 30), fill=255, width=width)
                x += L + rng.uniform(4, 18)
        else:
            d.line(wobble([(0, y), (diag, y + rng.normal(0, 3))], rng, jitter, 40), fill=255, width=width)
        y += spacing * rng.uniform(0.8, 1.25)
    im = im.rotate(angle, resample=Image.BILINEAR)
    l = (diag - w) // 2; t = (diag - h) // 2
    return im.crop((l, t, l + w, t + h))


def paper(size, rng, base=212, stains=True):
    w, h = size
    n = vnoise(w, h, 180, rng, 3)
    fib = rng.normal(0, 7, (h, w))
    arr = base - 26 * (n - 0.5) * 2 + fib
    if stains:
        for _ in range(4):
            cx, cy, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(60, 220)
            yy, xx = np.ogrid[:h, :w]
            dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
            ring = np.exp(-((dist - r) / 10) ** 2) * 7 + (dist < r) * 5
            arr -= ring
    yy, xx = np.mgrid[0:h, 0:w]
    vig = ((xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2)
    arr -= vig * 90
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def charcoal(size, rng, base=30, var=22):
    w, h = size
    n = vnoise(w, h, 140, rng, 4)
    arr = base + var * (n - 0.5) * 2 + rng.normal(0, 5, (h, w))
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def radial(size, cx, cy, r, power=1.6):
    w, h = size
    yy, xx = np.ogrid[:h, :w]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    return np.clip(1 - d, 0, 1) ** power


def layer(L, A):
    """Pack luminance + alpha into an LA image."""
    if isinstance(L, (int, float)):
        L = Image.new("L", A.size, int(L))
    return Image.merge("LA", (L, A))


def flat(size, val, mask):
    return layer(Image.new("L", size, val), mask)


def spruce(d, x, y, h, rng, fill=8):
    """Ink spruce silhouette with ragged branches; (x, y) = base of trunk."""
    tiers = int(h / 18) + 4
    for i in range(tiers):
        t = i / tiers
        ty = y - h * t
        wdt = (1 - t) * h * 0.32 + 3
        pts = [(x - wdt + rng.normal(0, 2), ty + rng.normal(0, 2)), (x, ty - h / tiers * 2.2), (x + wdt + rng.normal(0, 2), ty + rng.normal(0, 2))]
        d.polygon(pts, fill=fill)
    d.rectangle((x - 2, y - h * 0.08, x + 2, y + 4), fill=fill)


def figure(d, x, y, s, rng, fill=6, lean=0.0):
    """Small hiker silhouette, feet at (x, y), height s."""
    hx = x + lean * s
    d.ellipse((hx - s * 0.09, y - s, hx + s * 0.09, y - s * 0.82), fill=fill)
    body = [(hx - s * 0.13, y - s * 0.8), (hx + s * 0.13, y - s * 0.8), (x + s * 0.12, y - s * 0.42), (x - s * 0.12, y - s * 0.42)]
    d.polygon(body, fill=fill)
    d.polygon([(hx + s * 0.08, y - s * 0.82), (hx + s * 0.3, y - s * 0.75), (hx + s * 0.27, y - s * 0.45), (hx + s * 0.1, y - s * 0.45)], fill=fill)  # backpack
    d.line([(x - s * 0.06, y - s * 0.44), (x - s * 0.14, y)], fill=fill, width=max(2, int(s * 0.08)))
    d.line([(x + s * 0.06, y - s * 0.44), (x + s * 0.12, y)], fill=fill, width=max(2, int(s * 0.08)))
    d.line([(hx - s * 0.12, y - s * 0.75), (hx - s * 0.3, y - s * 0.1)], fill=fill, width=max(1, int(s * 0.03)))  # ski pole


def text_typed(d, xy, txt, f, fill, progress):
    n = int(len(txt) * max(0.0, min(1.0, progress)))
    d.text(xy, txt[:n], font=f, fill=fill)


def stamp(text, f, rng, color=CRIMSON, pad=26, angle=-8):
    tw = int(f.getlength(text)) + pad * 2
    th = int(f.size * 1.25) + pad * 2
    m = Image.new("L", (tw, th), 0); d = ImageDraw.Draw(m)
    d.rectangle((6, 6, tw - 6, th - 6), outline=255, width=9)
    d.text((tw // 2, th // 2), text, font=f, fill=255, anchor="mm")
    m = roughen(m, rng, 1.0, 90)
    holes = (rng.random((th, tw)) > 0.82).astype(np.uint8) * 255
    m = ImageChops.subtract(m, Image.fromarray(holes).filter(ImageFilter.GaussianBlur(0.6)))
    im = Image.new("RGBA", (tw, th), color + (0,)); im.putalpha(m.point(lambda v: int(v * 0.88)))
    return im.rotate(angle, expand=True, resample=Image.BICUBIC)
