#!/usr/bin/env python3
"""DARK TRACE · INK NOIR renderer (v3). Native 60 fps, 1080x1920, H.264 ~16 Mbps, AAC 48 kHz.

python3 fox_ink_render.py SCRIPT.json SCENES_MODULE OUT_DIR --model kokoro-v1.0.onnx --voices voices-v1.0.bin
       [--stills 1.0,5.5,...]   (render only these timestamps as JPG, for visual QC)

- Voice: Kokoro (Apache-2.0) with word timestamps from the model's own durations (fox_voice.py).
- Visuals: per-story storyboard module (e.g. fm001_scenes.py), drawn with ink.py. No third-party imagery.
- Scene changes happen exactly at narration-line boundaries; each change = ink-blot wipe + low hit in the sound.
"""
import argparse, importlib, json, math, os, subprocess, sys, wave
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageChops

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ink import W, H, CW, CH, CRIMSON, font, duotone_lut, vnoise  # noqa: E402
from fox_voice import Voice, map_display_words, align_lines  # noqa: E402

FPS = 60
GAP = 1.0        # beat between narration lines (transition + breath)
LEAD, TAIL = 0.9, 3.4
WIPE = 0.22      # half-length of the ink wipe

G = {}           # global render state (shared with forked workers)


def ease(u):
    u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)


# ------------------------------------------------------------------ audio
def sound_bed(total, sr, cuts, extra_hits, typing, atmo=None, voice=None):
    atmo = atmo or {}
    n = int(total * sr); t = np.arange(n) / sr
    rng = np.random.default_rng(3)
    lfo = 0.55 + 0.45 * np.sin(2 * np.pi * 0.05 * t)
    drone = (np.sin(2 * np.pi * 41.2 * t) + 0.6 * np.sin(2 * np.pi * 61.7 * t + 0.4 * np.sin(2 * np.pi * 0.11 * t))
             + 0.25 * np.sin(2 * np.pi * 123.5 * t)) * lfo
    wind = np.convolve(rng.standard_normal(n), np.ones(400) / 400, mode="same") * 6
    wind *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.09 * t + 1)
    bed = drone * float(atmo.get("drone", 0.035)) + wind * 0.02
    if atmo.get("static"):  # radio static: band-limited hiss with sparse crackles
        hiss = rng.standard_normal(n); hiss = hiss - np.convolve(hiss, np.ones(6) / 6, mode="same")
        crack = (rng.random(n) < 0.0009) * rng.standard_normal(n) * 6
        bed += (hiss * (0.7 + 0.3 * np.sin(2 * np.pi * 0.31 * t)) + crack) * float(atmo["static"])
    def hit(at, gain=0.16, f0=52):
        i = int(at * sr); m = int(1.6 * sr)
        if i < 0 or i + m >= n: return
        tt = np.arange(m) / sr
        boom = np.sin(2 * np.pi * (f0 - 14 * tt) * tt) * np.exp(-tt * 3.2)
        sw = rng.standard_normal(m) * np.exp(-((tt - 0.05) / 0.12) ** 2) * 0.25
        sw = np.convolve(sw, np.ones(30) / 30, mode="same")
        bed[i:i + m] += gain * (boom + sw)
    for c in cuts: hit(c)
    for c in extra_hits: hit(c, 0.22, 46)
    for c in typing:
        i = int(c * sr); m = int(0.018 * sr)
        if i + m < n:
            bed[i:i + m] += rng.standard_normal(m) * np.exp(-np.arange(m) / (0.004 * sr)) * 0.05
    for at, dur in atmo.get("swells", []):  # low rise into a reveal, ends on a hit
        i0, i1 = int(max(0, at - dur) * sr), int(at * sr)
        if i1 < n and i1 > i0:
            tt = np.arange(i1 - i0) / sr; k = tt / max(tt[-1], 1e-3)
            bed[i0:i1] += np.sin(2 * np.pi * (34 + 22 * k) * tt) * (k ** 2) * 0.12
            hit(at, 0.2, 44)
    for at in atmo.get("beeps", []):  # the signal itself: two soft radio pips
        for off in (0.0, 0.22):
            i = int((at + off) * sr); m = int(0.16 * sr)
            if i + m < n:
                tt = np.arange(m) / sr
                bed[i:i + m] += np.sin(2 * np.pi * 1320 * tt) * np.sin(np.pi * tt / tt[-1]) ** 2 * 0.09
    fade_in = 0.05 if atmo.get("cold_open") else 1.2
    fade = np.minimum(1, np.minimum(t / fade_in, (total - t) / 1.8))
    for at, dur in atmo.get("silences", []):  # true silence after a key word
        i0, i1 = int(at * sr), int((at + dur) * sr)
        ramp = np.ones(n); ramp[i0:i1] = 0.04
        r = int(0.06 * sr); ramp[max(0, i0 - r):i0] = np.linspace(1, 0.04, i0 - max(0, i0 - r))
        ramp[i1:i1 + r] = np.linspace(0.04, 1, len(ramp[i1:i1 + r]))
        fade = fade * ramp
    if voice is not None and atmo.get("duck"):  # keep the voice clean: bed drops under speech
        env = np.abs(voice[:n]) if len(voice) >= n else np.pad(np.abs(voice), (0, n - len(voice)))
        k = int(0.12 * sr); env = np.convolve(env, np.ones(k) / k, mode="same")
        env = np.clip(env / (env.max() + 1e-9) * 6, 0, 1)
        fade = fade * (1 - float(atmo["duck"]) * env)
    return bed * fade


# ------------------------------------------------------------------ frame composition
def camera_view(cam, p):
    """cam = (start, end) or a list of keyframes [(p, (x, y, z)), ...] for multi-move shots."""
    if isinstance(cam, list):
        p = max(0.0, min(1.0, p))
        for (pa, a), (pb, b) in zip(cam, cam[1:]):
            if pa <= p <= pb:
                e = ease((p - pa) / max(1e-6, pb - pa))
                return tuple(a[i] + (b[i] - a[i]) * e for i in range(3))
        return cam[-1][1]
    (x0, y0, z0), (x1, y1, z1) = cam
    e = ease(p)
    return x0 + (x1 - x0) * e, y0 + (y1 - y0) * e, z0 + (z1 - z0) * e


def xform(img, cx, cy, z, depth):
    # parallax: far layers move and zoom less than near ones
    k = 0.35 + 0.65 * depth
    ccx = CW / 2 + (cx - CW / 2) * k; ccy = CH / 2 + (cy - CH / 2) * k
    zz = 1 + (z - 1) * (0.45 + 0.55 * depth)
    s = 1 / zz
    return img.transform((W, H), Image.AFFINE, (s, 0, ccx - W / 2 * s, 0, s, ccy - H / 2 * s), Image.BILINEAR)


def to_canvas_xy(cx, cy, z, depth, ox, oy):
    k = 0.35 + 0.65 * depth
    ccx = CW / 2 + (cx - CW / 2) * k; ccy = CH / 2 + (cy - CH / 2) * k
    zz = 1 + (z - 1) * (0.45 + 0.55 * depth)
    return (ox - ccx) * zz + W / 2, (oy - ccy) * zz + H / 2


def render_scene(si, t):
    sc = G["scenes"][si]; tm = G["timeline"][si]
    span = max(0.01, tm["vis_end"] - tm["vis_start"])
    p_cam = (t - tm["vis_start"]) / span
    p = (t - tm["start"]) / max(0.01, tm["end"] - tm["start"])
    cx, cy, z = camera_view(sc["cam"], p_cam)
    dyn = G["dyns"][si](sc, max(0, min(1.05, p)), t, None) if G["dyns"][si] else []
    base = Image.new("L", (W, H), 0)
    crim = []
    for li, (img, depth) in enumerate(sc["layers"]):
        items = [d for d in dyn if d[0] == li]
        if items:
            img = img.copy()
            for _, im, (ox, oy) in items:
                if im.mode == "LA":
                    img.paste(im, (ox, oy), im)
                else:
                    img.paste(im, (ox, oy))
        out = xform(img, cx, cy, z, depth)
        Lc, A = out.split()
        base.paste(Lc, (0, 0), A)
    top_depth = sc["layers"][-1][1]
    for tag, im, (ox, oy) in dyn:
        if tag == "C":
            zz = 1 + (z - 1) * (0.45 + 0.55 * top_depth)
            x, y = to_canvas_xy(cx, cy, z, top_depth, ox, oy)
            im2 = im.resize((max(1, int(im.width * zz)), max(1, int(im.height * zz))), Image.BILINEAR)
            crim.append((im2, (int(x), int(y))))
    # snowfall in screen space
    if sc.get("snow"):
        d = ImageDraw.Draw(base); r = G["snow"]
        n = int(len(r) * min(1, sc["snow"] / 1.6))
        for k in range(n):
            sx, sy, sp, sz = r[k]
            y = (sy + t * sp) % (H + 40) - 20
            x = (sx + 30 * math.sin(t * 0.7 + k)) % W
            d.ellipse((x - sz, y - sz, x + sz, y + sz), fill=200)
    return base, crim


def render_frame(fi):
    t = fi / FPS
    TL = G["timeline"]
    si = max([i for i, tm in enumerate(TL) if tm["vis_start"] <= t] or [0])
    L, crim = render_scene(si, t)
    # ink-blot wipe around each cut
    for i, tm in enumerate(TL[1:], 1):
        dt = t - tm["vis_start"]
        if -WIPE <= dt <= WIPE:
            lvl = 1 - abs(dt) / WIPE  # 0 -> 1 (full ink at the cut) -> 0
            thr = int(255 * lvl * 1.08)
            mask = (G["blot"] < thr)
            arr = np.asarray(L).copy(); arr[mask] = 8
            L = Image.fromarray(arr)
            crim = [] if lvl > 0.6 else crim
    # paper grain, lower-third shade for captions, vignette
    arr = np.asarray(L, np.int16) + G["grain"][fi % len(G["grain"])]
    arr = (arr * G["shade"]).astype(np.int16)
    L = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    lut = G["lut"]
    rgb = Image.merge("RGB", (L.point(lut[0]), L.point(lut[1]), L.point(lut[2]))).convert("RGBA")
    for im, xy in crim:
        rgb.paste(im, xy, im)
    d = ImageDraw.Draw(rgb)
    # header
    if G.get("style") == "oneclue":  # match the 3D ONE CLUE look: small typewriter label, no bar
        d.text((44, 92), G["header"], font=G["f_head"], fill=(226, 220, 206, 235), anchor="lm")
    else:
        d.rectangle((60, 128, 68, 170), fill=CRIMSON + (255,))
        d.text((86, 149), G["header"], font=G["f_head"], fill=(216, 203, 176, 230), anchor="lm")
    # captions from real speech timestamps
    cur = next((c for c in G["chunks"] if c[0] <= t < c[1]), None)
    if cur:
        ws = cur[2]; f = G["f_cap"]
        if G.get("style") == "oneclue":
            ws = [(w.upper(), s0, e0) for w, s0, e0 in ws]
        wid = lambda x: d.textlength(" ".join(w for w, _, _ in x), font=f)
        lines = [ws]
        if wid(ws) > W - 160 and len(ws) > 1:
            mid = min(range(1, len(ws)), key=lambda m: max(wid(ws[:m]), wid(ws[m:])))
            lines = [ws[:mid], ws[mid:]]
        y = 1450 if len(lines) == 1 else 1400
        for ln in lines:
            x = (W - wid(ln)) / 2
            for w, s0, e0 in ln:
                lw = d.textlength(w, font=f)
                live = s0 <= t < e0 + 0.03
                if G.get("style") == "oneclue":  # spoken word turns red, as in the 3D videos
                    col = (214, 40, 40) if live else (236, 232, 222)
                else:
                    col = (236, 228, 210)
                    if live:
                        d.rectangle((x - 6, y + 104, x + lw + 6, y + 116), fill=(168, 36, 36, 255))
                d.text((x, y), w, font=f, fill=col, stroke_width=6, stroke_fill=(10, 10, 10))
                x += d.textlength(w + " ", font=f)
            y += 118
    return rgb.convert("RGB").tobytes()


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script"); ap.add_argument("scenes"); ap.add_argument("out_dir")
    ap.add_argument("--model", required=True); ap.add_argument("--voices", required=True)
    ap.add_argument("--stills", default=""); ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    S = json.load(open(a.script, encoding="utf-8"))
    vid = S["id"]; os.makedirs(a.out_dir, exist_ok=True)
    gap = float(S.get("gap", GAP)); lead = float(S.get("lead", LEAD)); tail = float(S.get("tail", TAIL))  # optional per-script pacing
    mod = importlib.import_module(a.scenes)

    # 1) narration, line by line, with word timestamps from the model
    v = Voice(a.model, a.voices, S.get("voice", "am_fenrir"), S.get("speed", 0.92))
    parts, timeline, model_wt, t = [], [], [], lead
    exact = []
    for i, sc in enumerate(S["scenes"]):
        tts = sc.get("tts", sc["text"])
        au, sr, wt, ex = v.say(tts); exact.append(ex)
        d = len(au) / sr
        timeline.append({"start": t, "end": t + d})
        model_wt.append([(t + s0, t + e0) for s0, e0 in wt])
        parts.append((t, au)); t += d + gap
    total = t - gap + tail
    for i, tm in enumerate(timeline):  # visual span: cut happens mid-gap before the line
        tm["vis_start"] = 0.0 if i == 0 else tm["start"] - gap * 0.55
        tm["vis_end"] = timeline[i + 1]["start"] - gap * 0.55 if i + 1 < len(timeline) else total
    voice = np.zeros(int(total * sr), np.float32)
    for st, au in parts:
        i = int(st * sr); voice[i:i + len(au)] += au
    if S.get("studio_voice"):  # clean "studio" chain: rumble cut, less mud, presence, gentle compression, de-ess
        tmpv = os.path.join(a.out_dir, "_voice_raw.wav")
        with wave.open(tmpv, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(voice, -1, 1) * 32767).astype(np.int16).tobytes())
        chain = ("highpass=f=75,equalizer=f=250:t=q:w=1:g=-2.5,equalizer=f=3200:t=q:w=1.2:g=2.5,"
                 "equalizer=f=9000:t=q:w=1:g=1.5,deesser=i=0.4,acompressor=threshold=-22dB:ratio=3:attack=4:release=90:makeup=2.5,"
                 "alimiter=limit=0.89")
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", tmpv, "-af", chain, "-ar", str(sr), "-ac", "1", "-f", "s16le", "-"],
                             capture_output=True).stdout
        pv = np.frombuffer(raw, np.int16).astype(np.float32) / 32767
        if len(pv) > len(voice) // 2:
            voice = np.pad(pv, (0, max(0, len(voice) - len(pv))))[:len(voice)]
        os.remove(tmpv)
    cuts = [tm["vis_start"] for tm in timeline[1:]]
    stamp_hits = [timeline[i]["start"] + (timeline[i]["end"] - timeline[i]["start"]) * f for i, f in S.get("stamp_hits", [])]
    typing = []
    for i, frac0, frac1, n in S.get("typing", []):
        tm = timeline[i]; d = tm["end"] - tm["start"]
        typing += list(np.linspace(tm["start"] + d * frac0, tm["start"] + d * frac1, n) + np.random.default_rng(1).normal(0, 0.012, n))
    A = S.get("atmo", {})
    at_line = lambda i, f: timeline[i]["start"] + (timeline[i]["end"] - timeline[i]["start"]) * f
    atmo = {"drone": A.get("drone", 0.035), "static": A.get("static", 0), "cold_open": A.get("cold_open", False),
            "beeps": [at_line(i, f) for i, f in A.get("beeps", [])] + list(A.get("beep_times", [])), "duck": A.get("duck", 0),
            "swells": [(at_line(i, f), d) for i, f, d in A.get("swells", [])],
            "silences": [(timeline[i]["end"], d) for i, d in A.get("silence_after_line", [])]}
    quiet = [timeline[i]["end"] for i, _ in A.get("silence_after_line", [])]
    cuts = [c for c in cuts if not any(0 <= c - q <= 1.2 for q in quiet)]  # no boom inside a silence
    mix = np.clip(voice + sound_bed(total, sr, cuts, stamp_hits, typing, atmo, voice), -1, 1)
    tmp = os.path.join(a.out_dir, "_tmp"); os.makedirs(tmp, exist_ok=True)
    with wave.open(f"{tmp}/mix.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((mix * 32767).astype(np.int16).tobytes())
    with wave.open(os.path.join(a.out_dir, f"{vid}_voice_only.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(voice, -1, 1) * 32767).astype(np.int16).tobytes())
    # word times measured on the finished mix by forced alignment (PocketSphinx); model times only as fallback
    pcm16 = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f"{tmp}/mix.wav", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                                         capture_output=True).stdout, np.int16)
    al = align_lines(pcm16, [(sc.get("tts", sc["text"]), tm["start"], tm["end"]) for sc, tm in zip(S["scenes"], timeline)])
    words, align_src = [], []
    for i, sc in enumerate(S["scenes"]):
        tts = sc.get("tts", sc["text"])
        wt = al[i] if al[i] else model_wt[i]
        align_src.append("forced-alignment" if al[i] else "model-durations")
        for w, (s0, e0) in map_display_words(sc["text"], tts, wt):
            words.append((w, s0, e0, i))
    json.dump([{"line": i + 1, "source": align_src[i], "words": [{"w": w, "start": round(s0, 3), "end": round(e0, 3)}
               for w, s0, e0, li in words if li == i]} for i in range(len(S["scenes"]))],
              open(os.path.join(a.out_dir, f"{vid}_word_timestamps.json"), "w"), indent=1, ensure_ascii=False)

    # caption chunks (<=3 words, break on punctuation, never across lines of narration)
    chunks, cur = [], []
    for k, (w, s0, e0, li) in enumerate(words):
        if cur and (len(cur) >= 3 or cur[-1][3] != li or len(" ".join(x[0] for x in cur + [(w,)])) > 18):
            chunks.append(cur); cur = []
        cur.append((w, s0, e0, li))
        if w[-1] in ".,:?!":
            chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    G["chunks"] = []
    for c in chunks:
        nxt_start = None
        G["chunks"].append([c[0][1] - 0.05, c[-1][2] + 0.12, [(w, s0, e0) for w, s0, e0, _ in c]])
    for k in range(len(G["chunks"]) - 1):  # no overlap
        G["chunks"][k][1] = min(G["chunks"][k][1], G["chunks"][k + 1][0])
    def ts(s):
        ms = int(round(s * 1000)); return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"
    with open(os.path.join(a.out_dir, f"{vid}.srt"), "w", encoding="utf-8") as f:
        for n, (s0, e0, ws) in enumerate(G["chunks"], 1):
            f.write(f"{n}\n{ts(s0)} --> {ts(e0)}\n{' '.join(w for w, _, _ in ws)}\n\n")

    # 2) scenes
    G["scenes"], G["dyns"] = [], []
    for k, (build, dyn) in enumerate(mod.SCENES):
        G["scenes"].append(build(np.random.default_rng(100 + k))); G["dyns"].append(dyn)
    G["timeline"] = timeline
    rng = np.random.default_rng(9)
    G["grain"] = [rng.integers(-9, 10, (H, W), dtype=np.int16) for _ in range(6)]
    yy = np.linspace(0, 1, H)[:, None]
    shade = 1 - 0.3 * np.exp(-((yy - 0.79) / 0.08) ** 2)
    xx = np.linspace(-1, 1, W)[None, :]
    shade = shade * (1 - 0.35 * np.clip((xx ** 2) * 0.6 + ((yy - 0.5) * 2) ** 2 * 0.5 - 0.15, 0, 1))
    G["shade"] = shade.astype(np.float32)
    nz = vnoise(W, H, 90, rng, 4)
    yy2, xx2 = np.mgrid[0:H, 0:W]
    dist = np.sqrt(((xx2 - W / 2) / W) ** 2 + ((yy2 - H / 2) / H) ** 2) / 0.71
    G["blot"] = ((dist * 0.55 + nz * 0.45) * 255).astype(np.int16)
    G["lut"] = duotone_lut()
    G["snow"] = [(rng.uniform(0, W), rng.uniform(0, H), rng.uniform(40, 110), rng.uniform(1.5, 3.8)) for _ in range(140)]
    G["f_cap"] = font("Oswald.ttf", 92, "Bold"); G["f_head"] = font("SpecialElite-Regular.ttf", 34)
    G["header"] = S.get("header", "DARK TRACE · CASE 001")
    G["style"] = S.get("style")
    if G["style"] == "oneclue":
        G["f_head"] = font("SpecialElite-Regular.ttf", 30)

    if a.stills:
        for s in a.stills.split(","):
            fi = int(float(s) * FPS)
            Image.frombytes("RGB", (W, H), render_frame(fi)).save(os.path.join(a.out_dir, f"still_{float(s):05.1f}.jpg"), quality=88)
        json.dump({"timeline": timeline, "total": total}, open(os.path.join(a.out_dir, "timeline.json"), "w"), indent=1)
        print("stills done", round(total, 2)); return

    # 3) loudness (two-pass) + encode
    m = subprocess.run(["ffmpeg", "-hide_banner", "-i", f"{tmp}/mix.wav", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    Lm = json.loads(m[m.rindex("{"):m.rindex("}") + 1])
    af = ("loudnorm=I=-14:TP=-1.5:LRA=11:linear=true:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:"
          "measured_thresh={input_thresh}:offset={target_offset}").format(**Lm)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-i", f"{tmp}/mix.wav", "-c:v", "libx264", "-preset", "medium",
                             "-profile:v", "high", "-b:v", "16M", "-maxrate", "19M", "-bufsize", "32M", "-tune", "grain",
                             "-g", "120", "-pix_fmt", "yuv420p", "-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                             "-ac", "2", "-shortest", "-movflags", "+faststart", os.path.join(a.out_dir, f"{vid}.mp4")],
                            stdin=subprocess.PIPE)
    nf = int(total * FPS)
    with Pool(a.workers) as pool:
        for k, buf in enumerate(pool.imap(render_frame, range(nf), chunksize=6)):
            proc.stdin.write(buf)
            if k % 600 == 0:
                print(f"frame {k}/{nf}", flush=True)
    proc.stdin.close(); proc.wait()
    json.dump({"timeline": timeline, "total": total, "word_alignment_exact": exact, "alignment_source": align_src,
               "storyboard": getattr(mod, "STORYBOARD", [])}, open(os.path.join(a.out_dir, f"{vid}_timeline.json"), "w"), indent=1)
    os.remove(f"{tmp}/mix.wav"); os.rmdir(tmp)
    print(json.dumps({"id": vid, "duration": round(total, 2), "frames": nf}))


if __name__ == "__main__":
    main()
