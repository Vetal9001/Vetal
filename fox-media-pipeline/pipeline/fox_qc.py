#!/usr/bin/env python3
"""FOX MEDIA technical QC for exported media.

Usage: python3 fox_qc.py VIDEO.mp4
Exit codes: 0=PASS, 1=FAIL, 2=UNKNOWN (QC could not complete).
"""
import json
import re
import subprocess
import sys
from fractions import Fraction


class QCError(RuntimeError):
    """Raised when the media cannot be inspected reliably."""


def parse_rate(value):
    """Parse ffprobe rates such as '60/1'; return None for unavailable rates."""
    if value in (None, "", "N/A", "0/0"):
        return None
    try:
        rate = float(Fraction(str(value)))
    except (ValueError, ZeroDivisionError, TypeError):
        return None
    return rate if rate > 0 else None


def parse_timestamps(output):
    """Parse one ffprobe PTS value per line; reject unavailable or malformed values."""
    values = []
    for line in output.splitlines():
        token = line.strip().split(",", 1)[0].strip()
        if not token:
            continue
        try:
            values.append(float(token))
        except ValueError as exc:
            raise QCError(f"Invalid frame timestamp from ffprobe: {token!r}") from exc
    if len(values) < 2:
        raise QCError("ffprobe returned fewer than two usable video frame timestamps")
    return values


def count_irregular_intervals(timestamps, target_fps=60, tolerance=0.002):
    """Count non-positive or off-cadence frame intervals against the target frame rate."""
    if not target_fps or target_fps <= 0:
        raise ValueError("target_fps must be positive")
    expected = 1.0 / target_fps
    return sum(
        1 for left, right in zip(timestamps, timestamps[1:])
        if right <= left or abs((right - left) - expected) > tolerance
    )


def parse_loudness(output):
    """Extract integrated loudness and sample peak from ffmpeg ebur128 output."""
    loudness = re.findall(r"I:\s+(-?[\d.]+) LUFS", output)
    peaks = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", output)
    if not loudness or not peaks:
        raise QCError("ffmpeg ebur128 output did not contain both integrated loudness and peak")
    return float(loudness[-1]), float(peaks[-1])


def evaluate_checks(metrics):
    """Return explicit PASS/FAIL checks. Missing measurements fail closed."""
    fps = metrics.get("fps_average")
    ratio = metrics.get("unique_frames_ratio")
    checks = {
        "MP4/H.264": metrics.get("is_mp4") is True and metrics.get("video_codec") == "h264",
        ">=1080x1920 9:16": (
            isinstance(metrics.get("width"), int)
            and isinstance(metrics.get("height"), int)
            and metrics["width"] >= 1080
            and metrics["height"] >= 1920
            and metrics.get("aspect_9_16") is True
        ),
        "60 fps real": (
            fps is not None and abs(fps - 60) < 0.01
            and metrics.get("irregular_frame_intervals") == 0
            and ratio is not None and ratio >= 0.95
        ),
        "12-20 Mbps": metrics.get("video_bitrate_mbps") is not None
            and 12 <= metrics["video_bitrate_mbps"] <= 20,
        "AAC 48 kHz": metrics.get("audio_codec") == "aac"
            and metrics.get("audio_sample_rate") == "48000",
        "A/V sync (<=50 ms length diff)": metrics.get("av_duration_diff_s") is not None
            and metrics["av_duration_diff_s"] <= 0.05,
        "no freezes": metrics.get("freezes_over_1s") == 0,
        "duration 15-90 s": metrics.get("duration_s") is not None
            and 15 <= metrics["duration_s"] <= 90,
        "loudness -16..-12 LUFS": metrics.get("loudness_lufs") is not None
            and -16 <= metrics["loudness_lufs"] <= -12,
        "true peak <= -1 dBFS": metrics.get("true_peak_dbfs") is not None
            and metrics["true_peak_dbfs"] <= -1.0,
    }
    return checks


def _checked_run(command):
    try:
        result = subprocess.run(command, capture_output=True, text=True)
    except OSError as exc:
        raise QCError(f"Unable to execute {command[0]}: {exc}") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "no diagnostic output").strip()
        raise QCError(f"Command failed ({result.returncode}): {command[0]}: {detail[-1200:]}")
    return result.stdout + result.stderr


def _number(value, label):
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise QCError(f"Missing or invalid {label}: {value!r}")
    if result < 0:
        raise QCError(f"Negative {label}: {result}")
    return result


def _frame_count(stream):
    for key in ("nb_read_frames", "nb_frames"):
        value = stream.get(key)
        if value not in (None, "", "N/A"):
            try:
                count = int(value)
                if count > 0:
                    return count
            except (TypeError, ValueError):
                pass
    raise QCError("ffprobe did not report a usable video frame count")


def main(path):
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format",
             "-count_frames", "-of", "json", path],
            capture_output=True, text=True
        )
    except OSError as exc:
        raise QCError(f"Unable to execute ffprobe: {exc}") from exc
    if probe.returncode != 0:
        raise QCError(f"ffprobe failed: {(probe.stderr or probe.stdout)[-1200:]}")
    try:
        data = json.loads(probe.stdout)
    except json.JSONDecodeError as exc:
        raise QCError(f"ffprobe returned invalid JSON: {exc}") from exc

    streams = data.get("streams", [])
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    if video is None:
        raise QCError("No video stream found")

    fmt = data.get("format", {})
    duration = _number(fmt.get("duration"), "container duration")
    video_duration = _number(video.get("duration", duration), "video duration")
    audio_duration = _number(audio.get("duration", 0), "audio duration") if audio else None
    avg_fps = parse_rate(video.get("avg_frame_rate"))
    if avg_fps is None:
        raise QCError("Video average frame rate is unavailable")
    frame_count = _frame_count(video)

    timestamp_output = _checked_run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "frame=pts_time", "-of", "csv=p=0", path
    ])
    timestamps = parse_timestamps(timestamp_output)
    irregular = count_irregular_intervals(timestamps, 60)

    duplicate_output = _checked_run([
        "ffmpeg", "-v", "info", "-i", path, "-vf",
        "mpdecimate=hi=64:lo=32:frac=0.33,showinfo", "-an", "-f", "null", "-"
    ])
    kept_frames = len(re.findall(r"\] n:\s*\d+", duplicate_output))
    freeze_output = _checked_run([
        "ffmpeg", "-i", path, "-vf", "freezedetect=n=0.0005:d=1",
        "-map", "0:v", "-f", "null", "-"
    ])
    freezes = len(re.findall(r"freeze_start", freeze_output))

    loudness = peak = None
    if audio:
        loudness_output = _checked_run([
            "ffmpeg", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"
        ])
        loudness, peak = parse_loudness(loudness_output)

    bitrate = video.get("bit_rate")
    try:
        bitrate_mbps = float(bitrate) / 1_000_000 if bitrate not in (None, "", "N/A") else None
    except (TypeError, ValueError):
        bitrate_mbps = None

    metrics = {
        "file": path.rsplit("/", 1)[-1],
        "container": fmt.get("format_name", ""),
        "is_mp4": "mp4" in fmt.get("format_name", ""),
        "video_codec": video.get("codec_name"),
        "resolution": f'{video.get("width")}x{video.get("height")}',
        "width": video.get("width"),
        "height": video.get("height"),
        "aspect_9_16": video.get("width", 0) * 16 == video.get("height", 0) * 9,
        "fps_declared": parse_rate(video.get("r_frame_rate")),
        "fps_average": round(avg_fps, 3),
        "frames": frame_count,
        "frames_expected": round(video_duration * 60),
        "irregular_frame_intervals": irregular,
        "unique_frames_ratio": round(kept_frames / frame_count, 3) if frame_count else None,
        "freezes_over_1s": freezes,
        "video_bitrate_mbps": round(bitrate_mbps, 2) if bitrate_mbps is not None else None,
        "audio_codec": audio.get("codec_name") if audio else None,
        "audio_sample_rate": audio.get("sample_rate") if audio else None,
        "audio": (
            f'{audio.get("codec_name")} {audio.get("sample_rate")} Hz {audio.get("channels")}ch'
            if audio else None
        ),
        "av_duration_diff_s": round(abs(video_duration - audio_duration), 3)
            if audio_duration is not None else None,
        "duration_s": round(duration, 2),
        "loudness_lufs": loudness,
        "true_peak_dbfs": peak,
    }
    checks = evaluate_checks(metrics)
    result = {**metrics, "checks": checks,
              "technical_status": "PASS" if all(checks.values()) else "FAIL"}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["technical_status"] == "PASS" else 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1]))
    except IndexError:
        print(json.dumps({"technical_status": "UNKNOWN", "error": "Usage: fox_qc.py VIDEO.mp4"}))
        sys.exit(2)
    except QCError as exc:
        print(json.dumps({"technical_status": "UNKNOWN", "error": str(exc)}, ensure_ascii=False, indent=2))
        sys.exit(2)
