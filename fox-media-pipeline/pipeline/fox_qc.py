#!/usr/bin/env python3
"""FOX MEDIA technical QC (standard V1.0). Measures the EXPORTED file, not project settings.
Usage: python3 fox_qc.py VIDEO.mp4  -> prints JSON, exit code 0 = PASS, 1 = FAIL
"""
import json, re, subprocess, sys
from fractions import Fraction


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout + r.stderr


def main(path):
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-count_frames",
                                    "-of", "json", path], capture_output=True, text=True).stdout)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    a = next((s for s in pr["streams"] if s["codec_type"] == "audio"), None)
    dur = float(pr["format"]["duration"])
    vdur = float(v["duration"]); adur = float(a["duration"]) if a else 0
    r_fps = float(Fraction(v["r_frame_rate"])); avg_fps = float(Fraction(v["avg_frame_rate"]))
    nb = int(v["nb_read_frames"])
    # frame timestamp regularity (dropped / irregular frames)
    ts = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=pts_time",
              "-of", "csv=p=0", path]).split()
    t = [float(x.strip(",")) for x in ts if x.strip(",")]
    deltas = [b - a_ for a_, b in zip(t, t[1:])]
    irregular = sum(1 for d in deltas if abs(d - 1 / 60) > 0.002)
    # duplicated frames (fake 60 fps) and freezes
    dup = run(["ffmpeg", "-v", "info", "-i", path, "-vf", "mpdecimate=hi=64:lo=32:frac=0.33,showinfo",
               "-an", "-f", "null", "-"])
    kept = len(re.findall(r"\] n:\s*\d+", dup))
    freeze = run(["ffmpeg", "-i", path, "-vf", "freezedetect=n=0.0005:d=1", "-map", "0:v", "-f", "null", "-"])
    freezes = len(re.findall(r"freeze_start", freeze))
    loud = run(["ffmpeg", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"])
    lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", loud)[-1])
    tp = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", loud)[-1])
    vbit = int(v.get("bit_rate", 0)) / 1e6
    res = {
        "file": path.split("/")[-1],
        "container": pr["format"]["format_name"],
        "video_codec": f'{v["codec_name"]} ({v.get("profile")})',
        "resolution": f'{v["width"]}x{v["height"]}',
        "aspect_9_16": v["width"] * 16 == v["height"] * 9,
        "fps_declared": r_fps, "fps_average": round(avg_fps, 3),
        "frames": nb, "frames_expected": round(vdur * 60),
        "irregular_frame_intervals": irregular,
        "unique_frames_ratio": round(kept / nb, 3) if nb else 0,
        "freezes_over_1s": freezes,
        "video_bitrate_mbps": round(vbit, 2),
        "audio": f'{a["codec_name"]} {a["sample_rate"]} Hz {a["channels"]}ch' if a else None,
        "av_duration_diff_s": round(abs(vdur - adur), 3),
        "duration_s": round(dur, 2),
        "loudness_lufs": lufs, "true_peak_dbfs": tp,
    }
    checks = {
        "MP4/H.264": "mp4" in res["container"] and v["codec_name"] == "h264",
        ">=1080x1920 9:16": v["width"] >= 1080 and v["height"] >= 1920 and res["aspect_9_16"],
        "60 fps real": abs(avg_fps - 60) < 0.01 and irregular == 0 and res["unique_frames_ratio"] >= 0.95,
        "12-20 Mbps": 12 <= vbit <= 20,
        "AAC 48 kHz": bool(a) and a["codec_name"] == "aac" and a["sample_rate"] == "48000",
        "A/V sync (<=50 ms length diff)": res["av_duration_diff_s"] <= 0.05,
        "no freezes": freezes == 0,
        "duration 15-90 s": 15 <= dur <= 90,
        "loudness -16..-12 LUFS": -16 <= lufs <= -12,
        "true peak <= -1 dBFS": tp <= -1.0,
    }
    res["checks"] = checks
    res["technical_status"] = "PASS" if all(checks.values()) else "FAIL"
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["technical_status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
