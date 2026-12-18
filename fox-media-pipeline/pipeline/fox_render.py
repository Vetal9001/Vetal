#!/usr/bin/env python3
"""FOX MEDIA renderer v2 (DARK / English). JSON script -> native 60 fps 1080x1920 MP4
with AI voice (Kokoro, Apache-2.0), own procedural visuals, own synthesized sound bed,
burned-in word-highlight captions, SRT and post text.

Usage: python3 fox_render.py SCRIPT.json OUT_DIR --model kokoro-v1.0.onnx --voices voices-v1.0.bin
Needs: ffmpeg, pillow, numpy, kokoro-onnx, soundfile (pip).
Every frame is computed at its own timestamp (real 60 fps, no interpolation, no duplicates).
No third-party footage, music or images are used.
"""
import argparse, json, math, os, re, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 60
F_CAP = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
F_KEY = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
F_MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf"
RED = (214, 32, 44)
GAP = 0.35  # pause between scenes, seconds


def tts_all(scenes, model, voices, voice, speed):
    from kokoro_onnx import Kokoro
    k = Kokoro(model, voices)
    out = []
    for sc in scenes:
        s, sr = k.create(sc.get("tts", sc["text"]), voice=voice, speed=speed, lang="en-us")
        out.append(np.asarray(s, np.float32))
    return out, sr


def sound_bed(seconds, sr, scene_starts):
    """Own synthesized dark drone + soft low hits on scene changes."""
    t = np.arange(int(seconds * sr)) / sr
    lfo = 0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * t)
    drone = (np.sin(2 * np.pi * 55 * t) + 0.5 * np.sin(2 * np.pi * 82.41 * t)
             + 0.25 * np.sin(2 * np.pi * 110.3 * t + 0.3 * np.sin(2 * np.pi * 0.2 * t))) * lfo
    rng = np.random.default_rng(3)
    air = np.convolve(rng.standard_normal(len(t)), np.ones(200) / 200, mode="same") * 2.5
    bed = drone / 1.75 * 0.05 + air * 0.012
    for st in scene_starts[1:]:
        i = int(st * sr); n = int(1.2 * sr)
        if i + n < len(t):
            tt = np.arange(n) / sr
            bed[i:i + n] += 0.10 * np.sin(2 * np.pi * (48 - 10 * tt) * tt) * np.exp(-tt * 4)
    fade = np.minimum(1, np.minimum(t / 1.0, (seconds - t) / 1.5))
    return bed * fade


def chunk_words(text, max_words=3, max_chars=16):
    chunks, cur = [], []
    for w in text.split():
        if cur and (len(cur) >= max_words or len(" ".join(cur + [w])) > max_chars):
            chunks.append(cur); cur = []
        cur.append(w)
        if re.search(r"[.:!?,]$", w):
            chunks.append(cur); cur = []
    if cur:
        chunks.append(cur)
    return chunks


def word_timings(text, start, dur):
    words = text.split()
    wts = [len(re.sub(r"\W", "", w)) + 2 + (4 if re.search(r"[.:!?]$", w) else 2 if w.endswith(",") else 0)
           for w in words]
    tot = sum(wts); out, t = [], start
    for w, k in zip(words, wts):
        d = dur * k / tot; out.append((w, t, t + d)); t += d
    return out


def srt_time(s):
    ms = int(round(s * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script"); ap.add_argument("out_dir")
    ap.add_argument("--model", required=True); ap.add_argument("--voices", required=True)
    ap.add_argument("--speed", type=float, default=1.0)
    a = ap.parse_args()
    S = json.load(open(a.script, encoding="utf-8"))
    vid = S["id"]
    os.makedirs(a.out_dir, exist_ok=True)
    tmp = os.path.join(a.out_dir, "_tmp"); os.makedirs(tmp, exist_ok=True)

    # 1) Voice per scene -> exact scene timings
    parts, SR = tts_all(S["scenes"], a.model, a.voices, S.get("voice", "am_fenrir"), a.speed)
    lead = 0.4
    voice, scenes, t = [np.zeros(int(lead * SR), np.float32)], [], lead
    for sc, au in zip(S["scenes"], parts):
        d = len(au) / SR
        scenes.append({**sc, "start": t, "end": t + d})
        voice += [au, np.zeros(int(GAP * SR), np.float32)]
        t += d + GAP
    total = t + 0.8
    voice = np.concatenate(voice); voice = np.pad(voice, (0, int(total * SR) - len(voice)))
    mix = np.clip(voice + sound_bed(total, SR, [s["start"] for s in scenes]), -1, 1)
    with wave.open(f"{tmp}/mix.wav", "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())

    # 2) Captions + SRT
    chunks = []
    for sc in scenes:
        wt = word_timings(sc["text"], sc["start"], sc["end"] - sc["start"]); i = 0
        for ch in chunk_words(sc["text"]):
            ws = wt[i:i + len(ch)]; i += len(ch)
            chunks.append((ws[0][1], ws[-1][2], ws))
    with open(os.path.join(a.out_dir, f"{vid}.srt"), "w", encoding="utf-8") as f:
        for n, (cs, ce, ws) in enumerate(chunks, 1):
            f.write(f"{n}\n{srt_time(cs)} --> {srt_time(ce)}\n{' '.join(w for w, _, _ in ws)}\n\n")

    # 3) Static layers (drawn once)
    rng = np.random.default_rng(7)
    fog = Image.fromarray((rng.random((60, 34)) * 255).astype(np.uint8)).resize((W // 4, H // 2), Image.BICUBIC)
    fog = np.asarray(fog.filter(ImageFilter.GaussianBlur(18)), np.float32) / 255  # (960, 270), tall for scrolling
    yy, xx = np.mgrid[0:H // 4, 0:W // 4]
    vign = 1 - np.clip(((xx - W / 8) / (W / 8)) ** 2 * 0.35 + ((yy - H / 8) / (H / 8)) ** 2 * 0.45, 0, 1)
    grain = [rng.integers(-7, 8, (H, W, 1), dtype=np.int16) for _ in range(8)]
    f_cap = ImageFont.truetype(F_CAP, 88)
    f_mono = ImageFont.truetype(F_MONO, 34)
    f_title = ImageFont.truetype(F_CAP, 50)
    keys = []
    for sc in scenes:
        size = 330  # shrink until the word fits 860 px (leaves room for the push-in)
        while ImageFont.truetype(F_KEY, size).getlength(sc["key"]) > 860:
            size -= 6
        f = ImageFont.truetype(F_KEY, size)
        im = Image.new("L", (W, 420), 0); d = ImageDraw.Draw(im)
        d.text((W // 2, 210), sc["key"], font=f, fill=255, anchor="mm")
        keys.append(im)
    top = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(top)
    d.rectangle((60, 168, 74, 214), fill=RED)
    d.text((92, 191), f"{S['series']} · {vid}", font=f_mono, fill=(235, 235, 235, 220), anchor="lm")
    d.text((60, 236), S["title"].upper(), font=f_title, fill=(255, 255, 255))

    # two-pass loudness normalisation to -14 LUFS
    m = subprocess.run(["ffmpeg", "-hide_banner", "-i", f"{tmp}/mix.wav", "-af",
                        "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    L = json.loads(m[m.rindex("{"):m.rindex("}") + 1])
    af = ("loudnorm=I=-14:TP=-1.5:LRA=11:linear=true:measured_I={input_i}:measured_TP={input_tp}:"
          "measured_LRA={input_lra}:measured_thresh={input_thresh}:offset={target_offset}").format(**L)
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", f"{tmp}/mix.wav",
                             "-c:v", "libx264", "-preset", "medium", "-profile:v", "high", "-b:v", "16M",
                             "-tune", "grain", "-maxrate", "19M", "-bufsize", "32M", "-g", "120",
                             "-pix_fmt", "yuv420p", "-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                             "-ac", "2", "-shortest", "-movflags", "+faststart",
                             os.path.join(a.out_dir, f"{vid}.mp4")], stdin=subprocess.PIPE)

    nframes = int(total * FPS)
    for fi in range(nframes):
        ts = fi / FPS
        si = max([i for i, sc in enumerate(scenes) if sc["start"] - 0.1 <= ts] or [0])
        age = ts - (scenes[si]["start"] - 0.1)
        # fog background (quarter res), scrolling slowly upward, with vignette
        off = (ts * 9) % (H // 4); o0 = int(off); fr = off - o0  # sub-pixel scroll: smooth at 60 fps
        fg = (1 - fr) * np.roll(fog, -o0, axis=0)[: H // 4] + fr * np.roll(fog, -o0 - 1, axis=0)[: H // 4]
        lum = (10 + 52 * fg) * vign
        if age < 0.12:  # short flicker on scene change
            lum = lum * (1.6 if int(age * 60) % 2 == 0 else 0.5)
        small = np.stack([lum * 1.05, lum * 0.92, lum * 0.95], -1).clip(0, 255).astype(np.uint8)
        bg = np.asarray(Image.fromarray(small).resize((W, H), Image.BILINEAR)).astype(np.int16)
        frame = Image.fromarray(np.clip(bg + grain[fi % len(grain)], 0, 255).astype(np.uint8)).convert("RGBA")
        # big key word: slow push-in, red, fades in
        k = keys[si]; sc_ = 1.0 + 0.04 * min(age, 6) / 6
        kk = k.resize((int(W * sc_), int(420 * sc_)), Image.BILINEAR)
        alpha = min(1.0, age / 0.5) * 0.9
        layer = Image.new("RGBA", kk.size, RED + (0,))
        layer.putalpha(kk.point(lambda v, al=alpha: int(v * al)))
        jitter = int(3 * math.sin(ts * 37)) if age < 0.3 else 0
        frame.alpha_composite(layer, ((W - kk.width) // 2 + jitter, 640 - kk.height // 2))
        frame.alpha_composite(top)
        dr = ImageDraw.Draw(frame)
        # captions, current word in red
        cur = next((c for c in chunks if c[0] <= ts < c[1] + 0.1), None)
        if cur:
            ws_ = cur[2]
            def wid(x): return dr.textlength(" ".join(w for w, _, _ in x), font=f_cap)
            lines = [ws_]
            if wid(ws_) > W - 140 and len(ws_) > 1:
                mid = min(range(1, len(ws_)), key=lambda m_: max(wid(ws_[:m_]), wid(ws_[m_:])))
                lines = [ws_[:mid], ws_[mid:]]
            y = 1160 if len(lines) == 1 else 1100
            for ln in lines:
                x = (W - wid(ln)) / 2
                for w, s0, e0 in ln:
                    col = RED if s0 <= ts < e0 + 0.04 else (255, 255, 255)
                    dr.text((x, y), w, font=f_cap, fill=col, stroke_width=7, stroke_fill=(0, 0, 0))
                    x += dr.textlength(w + " ", font=f_cap)
                y += 110
        dr.rectangle((0, H - 10, int(W * ts / total), H), fill=RED)
        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close(); proc.wait()

    p = S["post"]
    with open(os.path.join(a.out_dir, f"{vid}_post.txt"), "w", encoding="utf-8") as f:
        f.write(f"{vid} | {S['title']}\n\nTikTok caption:\n{p['caption']}\n{' '.join(p['hashtags'])}\n\n"
                f"YouTube Shorts title:\n{p['youtube_title']}\n\nYouTube description:\n{p['caption']}\n"
                f"{' '.join(p['hashtags'])}\n\nVoice: AI-generated (synthetic). Visuals and sound: original.\n"
                f"Disclose as AI-generated content when the platform asks.\n\nFact sources:\n"
                + "\n".join("- " + s for s in S.get("sources", [])) + "\n")
    for fn in os.listdir(tmp):
        os.remove(os.path.join(tmp, fn))
    os.rmdir(tmp)
    print(json.dumps({"id": vid, "duration": round(total, 2), "scenes": len(scenes)}))


if __name__ == "__main__":
    main()
